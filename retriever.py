r"""RBAC-filtered Hybrid (Vector + BM25 RRF) ChromaDB retriever.

Enforces role permissions INSIDE the ChromaDB vector search query using
boolean metadata flags (`role_employee`, `role_hr`, `role_finance`, `role_admin`).
Unauthorized documents are NEVER retrieved, BM25-scored, or placed into the LLM prompt.

Hybrid mode fuses:
  - Semantic cosine similarity (`gemini-embedding-001` via ChromaDB)
  - Pure-Python BM25Okapi keyword scoring over the ALREADY RBAC-filtered pool
    (excellent for exact IDs like `EMP-1001`, codes, and spreadsheet figures)
using Reciprocal Rank Fusion (RRF).

Usage:
    .\venv\Scripts\python.exe retriever.py
    .\venv\Scripts\python.exe retriever.py --query "EMP-1004" --mode hybrid
"""

from __future__ import annotations

import argparse
import difflib
import math
import os
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import chromadb
from dotenv import load_dotenv

from ingest import CHROMA_DIR, COLLECTION_NAME, gemini_embed_texts

load_dotenv()

VALID_ROLES = ("employee", "hr", "finance", "admin")
ROLE_TO_FLAG: dict[str, str] = {role: f"role_{role}" for role in VALID_ROLES}
DEFAULT_TOP_K = 5
DEFAULT_MAX_DISTANCE = float(os.getenv("RETRIEVER_MAX_DISTANCE", "0.34"))
DEFAULT_FALLBACK_MAX_DISTANCE = float(os.getenv("RETRIEVER_FALLBACK_MAX_DISTANCE", "0.46"))
DEFAULT_RETRIEVER_MODE = os.getenv("RETRIEVER_MODE", "hybrid").strip().lower()
RRF_K = 60
BM25_K1 = 1.5
BM25_B = 0.75
FUZZY_CUTOFF = 0.76
FUZZY_MIN_LEN = 4

# Common English stopwords skipped during BM25 tokenization so filler words
# like "what", "is", "the" never create false keyword matches on restricted queries.
_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
        "for", "from", "how", "i", "in", "is", "it", "many", "me", "my", "of",
        "on", "or", "our", "per", "tell", "that", "the", "their", "them", "they",
        "this", "to", "us", "was", "we", "were", "what", "when", "where", "which",
        "who", "will", "with", "would", "you", "your", "about", "get", "give",
    }
)
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")
_CODE_TOKEN_RE = re.compile(r"^[a-z]{2,6}-\d{2,6}$", re.IGNORECASE)

QueryEmbedFn = Callable[[list[str], str], list[list[float]]]


@dataclass
class RetrievedChunk:
    """Single permitted document chunk returned by the RBAC retriever."""

    chunk_id: str
    source_id: str
    text: str
    filename: str
    file_type: str
    section: str
    access_level: str
    distance: float
    similarity: float
    metadata: dict = field(default_factory=dict)
    bm25_score: float = 0.0
    rrf_score: float = 0.0
    match_type: str = "vector"  # "vector" | "bm25" | "hybrid"


def tokenize(text: str) -> list[str]:
    """Lowercase tokenizer preserving hyphenated IDs like `emp-1001`."""
    tokens: list[str] = []
    for raw in _TOKEN_RE.findall((text or "").lower()):
        if raw in _STOPWORDS:
            continue
        if len(raw) == 1 and not raw.isdigit():
            continue
        tokens.append(raw)
        # Also emit split pieces for hyphenated codes (e.g., emp-1001 -> emp, 1001).
        if "-" in raw or "_" in raw:
            for part in re.split(r"[-_]+", raw):
                if part and part not in _STOPWORDS and len(part) > 1:
                    tokens.append(part)
    return tokens


def _expand_fuzzy_query_tokens(
    query_tokens: list[str],
    permitted_vocab: set[str],
) -> tuple[list[str], set[str]]:
    """Correct typos using only the vocabulary of already RBAC-permitted chunks.

    Returns `(expanded_tokens, matched_vocab_terms)` where `matched_vocab_terms`
    are exact or fuzzy-corrected tokens that actually exist in `permitted_vocab`.
    Unauthorized documents are NEVER inspected for spelling suggestions.
    """
    if not query_tokens or not permitted_vocab:
        return list(query_tokens), set()

    vocab_list = sorted(t for t in permitted_vocab if len(t) >= FUZZY_MIN_LEN)
    expanded: list[str] = []
    matched: set[str] = set()
    for tok in query_tokens:
        expanded.append(tok)
        if tok in permitted_vocab:
            matched.add(tok)
            continue
        if len(tok) >= FUZZY_MIN_LEN and not _CODE_TOKEN_RE.match(tok):
            close = difflib.get_close_matches(tok, vocab_list, n=1, cutoff=FUZZY_CUTOFF)
            if close:
                corrected = close[0]
                expanded.append(corrected)
                matched.add(corrected)
    return expanded, matched


def _bm25_rank(
    query_tokens: list[str],
    docs: list[str],
    doc_tokens_list: list[list[str]] | None = None,
) -> list[float]:
    """Compute BM25Okapi scores for `query_tokens` over a list of permitted docs."""
    n_docs = len(docs)
    if n_docs == 0 or not query_tokens:
        return [0.0] * n_docs

    if doc_tokens_list is None:
        doc_tokens_list = [tokenize(d) for d in docs]
    doc_freqs: Counter[str] = Counter()
    tf_list: list[Counter[str]] = []
    lengths: list[int] = []

    for toks in doc_tokens_list:
        counts = Counter(toks)
        tf_list.append(counts)
        lengths.append(len(toks))
        for tok in counts.keys():
            doc_freqs[tok] += 1

    avgdl = (sum(lengths) / n_docs) if n_docs else 1.0
    if avgdl == 0:
        return [0.0] * n_docs

    unique_q = list(dict.fromkeys(query_tokens))
    scores: list[float] = []
    for counts, dl in zip(tf_list, lengths):
        score = 0.0
        for term in unique_q:
            tf = counts.get(term, 0)
            if tf == 0:
                continue
            df = doc_freqs.get(term, 0)
            idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1.0)
            denom = tf + BM25_K1 * (1.0 - BM25_B + BM25_B * (dl / avgdl))
            score += idf * ((tf * (BM25_K1 + 1.0)) / denom)
        scores.append(score)

    return scores


class RBACRetriever:
    """Queries ChromaDB with mandatory server-side RBAC metadata filtering."""

    def __init__(
        self,
        chroma_dir: Path = CHROMA_DIR,
        collection_name: str = COLLECTION_NAME,
        embed_fn: QueryEmbedFn | None = None,
        max_distance: float | None = DEFAULT_MAX_DISTANCE,
        mode: str = DEFAULT_RETRIEVER_MODE,
    ) -> None:
        self.chroma_dir = Path(chroma_dir)
        self.collection_name = collection_name
        self.embed_fn = embed_fn or gemini_embed_texts
        self.max_distance = max_distance
        self.mode = mode if mode in {"hybrid", "vector"} else "hybrid"

        self.client = chromadb.PersistentClient(path=str(self.chroma_dir))
        self.collection = self.client.get_collection(name=self.collection_name)

    @staticmethod
    def normalize_role(role: str) -> str:
        normalized = (role or "").strip().lower()
        if normalized not in ROLE_TO_FLAG:
            valid = ", ".join(VALID_ROLES)
            raise ValueError(f"Invalid role '{role}'. Must be one of: {valid}")
        return normalized

    def get_role_filter(self, role: str) -> dict[str, bool]:
        """Return the ChromaDB `where` filter clause for a user role."""
        normalized = self.normalize_role(role)
        return {ROLE_TO_FLAG[normalized]: True}

    def retrieve(
        self,
        query: str,
        role: str,
        top_k: int = DEFAULT_TOP_K,
        max_distance: float | None = None,
        mode: str | None = None,
    ) -> list[RetrievedChunk]:
        """Retrieve only chunks the given role is permitted to access.

        RBAC is applied directly inside ChromaDB (`where={role_flag: True}`).
        In `hybrid` mode, BM25 keyword scores are computed strictly over the
        RBAC-permitted pool and fused with vector similarity via RRF.
        """
        cleaned_query = (query or "").strip()
        if not cleaned_query:
            return []

        normalized_role = self.normalize_role(role)
        role_flag = ROLE_TO_FLAG[normalized_role]
        where_clause = {role_flag: True}
        threshold = self.max_distance if max_distance is None else max_distance
        active_mode = (mode or self.mode).strip().lower()

        # Step 1: Vector search inside ChromaDB with mandatory RBAC filter.
        query_embedding = self.embed_fn([cleaned_query], "RETRIEVAL_QUERY")[0]
        fetch_n = max(top_k * 2, 10) if active_mode == "hybrid" else top_k

        vec_results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=fetch_n,
            where=where_clause,
            include=["documents", "metadatas", "distances"],
        )

        vec_ids = (vec_results.get("ids") or [[]])[0]
        vec_docs = (vec_results.get("documents") or [[]])[0]
        vec_metas = (vec_results.get("metadatas") or [[]])[0]
        vec_dists = (vec_results.get("distances") or [[]])[0]

        vec_hits: dict[str, dict] = {}
        vec_rank_map: dict[str, int] = {}
        for rank, (cid, doc, meta, dist) in enumerate(
            zip(vec_ids, vec_docs, vec_metas, vec_dists), start=1
        ):
            if meta.get(role_flag) is not True:
                continue
            dist_f = float(dist)
            if threshold is None or dist_f <= threshold:
                vec_hits[cid] = {
                    "chunk_id": cid,
                    "doc": doc,
                    "meta": dict(meta),
                    "distance": dist_f,
                }
                vec_rank_map[cid] = rank

        # Fast path for pure vector mode.
        if active_mode == "vector":
            ordered = sorted(vec_hits.values(), key=lambda x: x["distance"])[:top_k]
            return [
                RetrievedChunk(
                    chunk_id=item["chunk_id"],
                    source_id=f"S{idx}",
                    text=item["doc"],
                    filename=str(item["meta"].get("filename", "unknown")),
                    file_type=str(item["meta"].get("file_type", "unknown")),
                    section=str(item["meta"].get("section", "General")),
                    access_level=str(item["meta"].get("access_level", "Unknown")),
                    distance=round(item["distance"], 4),
                    similarity=round(max(0.0, 1.0 - item["distance"]), 4),
                    metadata=item["meta"],
                    bm25_score=0.0,
                    rrf_score=round(1.0 / (RRF_K + idx), 5),
                    match_type="vector",
                )
                for idx, item in enumerate(ordered, start=1)
            ]

        # Step 2: BM25 over ALREADY RBAC-filtered permitted pool (0 unauthorized docs fetched).
        permitted_pool = self.collection.get(
            where=where_clause,
            include=["documents", "metadatas"],
        )
        p_ids = permitted_pool.get("ids") or []
        p_docs = permitted_pool.get("documents") or []
        p_metas = permitted_pool.get("metadatas") or []

        # Defense-in-depth metadata check.
        safe_pool = [
            (cid, doc, dict(meta))
            for cid, doc, meta in zip(p_ids, p_docs, p_metas)
            if meta.get(role_flag) is True
        ]
        pool_by_id = {cid: (doc, meta) for cid, doc, meta in safe_pool}

        query_tokens = tokenize(cleaned_query)
        code_tokens = {t for t in query_tokens if _CODE_TOKEN_RE.match(t)}
        has_exact_code = bool(code_tokens)

        # Pre-tokenize permitted pool once so we can build a safe vocabulary for
        # typo tolerance (fuzzy matching never touches unauthorized chunks).
        pool_docs = [doc for _, doc, _ in safe_pool]
        pool_doc_tokens = [tokenize(doc) for doc in pool_docs]
        permitted_vocab = {tok for toks in pool_doc_tokens for tok in toks}
        expanded_query_tokens, _ = _expand_fuzzy_query_tokens(query_tokens, permitted_vocab)

        bm25_scores_list = _bm25_rank(expanded_query_tokens, pool_docs, pool_doc_tokens)
        bm25_score_map: dict[str, float] = {
            cid: score for (cid, _, _), score in zip(safe_pool, bm25_scores_list)
        }
        expanded_query_set = set(expanded_query_tokens)

        # BM25 boosts/re-ranks chunks that passed the semantic distance threshold.
        # Outside `max_distance`, a BM25-only hit is admitted when:
        #   - it matches an exact identifier code from the query (e.g., EMP-1004), OR
        #   - it has a strong exact/fuzzy-corrected keyword match (`score >= 1.8`)
        #     against a permitted chunk (helps typos like "architcture" -> "architecture"
        #     or short queries like "what is architecture" on uploaded docs).
        bm25_qualified: list[tuple[str, float]] = []
        for (cid, doc_text, _), doc_toks in zip(safe_pool, pool_doc_tokens):
            score = bm25_score_map.get(cid, 0.0)
            if cid in vec_hits:
                if score >= 0.5:
                    bm25_qualified.append((cid, score))
            elif has_exact_code and score > 0:
                if code_tokens & set(doc_toks):
                    bm25_qualified.append((cid, score))
            elif score >= 1.8 and (expanded_query_set & set(doc_toks)):
                bm25_qualified.append((cid, score))
            elif threshold is None and score >= 1.8:
                bm25_qualified.append((cid, score))
        bm25_qualified.sort(key=lambda pair: pair[1], reverse=True)
        bm25_rank_map = {
            cid: rank for rank, (cid, _) in enumerate(bm25_qualified[:fetch_n], start=1)
        }

        # Step 3: Reciprocal Rank Fusion (Vector + BM25).
        # Distance lookup for BM25-only hits uses raw vector distance if available.
        all_vec_dist_map = {cid: float(d) for cid, d in zip(vec_ids, vec_dists)}

        candidate_ids = set(vec_rank_map.keys()) | set(bm25_rank_map.keys())
        fused: list[dict] = []
        for cid in candidate_ids:
            if cid not in pool_by_id:
                continue
            doc, meta = pool_by_id[cid]
            in_vec = cid in vec_rank_map
            in_bm25 = cid in bm25_rank_map

            rrf = 0.0
            if in_vec:
                rrf += 0.6 / (RRF_K + vec_rank_map[cid])
            if in_bm25:
                rrf += 0.4 / (RRF_K + bm25_rank_map[cid])

            match_type = "hybrid" if (in_vec and in_bm25) else ("vector" if in_vec else "bm25")
            dist_val = vec_hits[cid]["distance"] if in_vec else all_vec_dist_map.get(cid, 0.5)
            similarity = round(max(0.0, 1.0 - dist_val), 4)

            fused.append(
                {
                    "chunk_id": cid,
                    "doc": doc,
                    "meta": meta,
                    "distance": round(dist_val, 4),
                    "similarity": similarity,
                    "bm25_score": round(bm25_score_map.get(cid, 0.0), 3),
                    "rrf_score": round(rrf, 5),
                    "match_type": match_type,
                }
            )

        fused.sort(key=lambda item: (item["rrf_score"], item["similarity"]), reverse=True)
        top_items = fused[:top_k]

        return [
            RetrievedChunk(
                chunk_id=item["chunk_id"],
                source_id=f"S{idx}",
                text=item["doc"],
                filename=str(item["meta"].get("filename", "unknown")),
                file_type=str(item["meta"].get("file_type", "unknown")),
                section=str(item["meta"].get("section", "General")),
                access_level=str(item["meta"].get("access_level", "Unknown")),
                distance=item["distance"],
                similarity=item["similarity"],
                metadata=item["meta"],
                bm25_score=item["bm25_score"],
                rrf_score=item["rrf_score"],
                match_type=item["match_type"],
            )
            for idx, item in enumerate(top_items, start=1)
        ]

    def count_permitted_chunks(self, role: str) -> int:
        """Return total number of indexed chunks accessible by the given role."""
        where_clause = self.get_role_filter(role)
        result = self.collection.get(where=where_clause, include=[])
        return len(result.get("ids") or [])


def verify_rbac_query(
    query: str = "bonus",
    top_k: int = DEFAULT_TOP_K,
    max_distance: float | None = DEFAULT_MAX_DISTANCE,
    mode: str = "hybrid",
    chroma_dir: Path = CHROMA_DIR,
    embed_fn: QueryEmbedFn | None = None,
) -> dict[str, list[RetrievedChunk]]:
    """Run the same query across all 4 roles and print a clean RBAC verification matrix."""
    retriever = RBACRetriever(
        chroma_dir=chroma_dir,
        embed_fn=embed_fn,
        max_distance=max_distance,
        mode=mode,
    )

    print(f"RBAC Verification ({mode}) for query: {query!r} (max_distance={max_distance})")
    print("-" * 78)
    outputs: dict[str, list[RetrievedChunk]] = {}
    for role in VALID_ROLES:
        chunks = retriever.retrieve(query=query, role=role, top_k=top_k, mode=mode)
        outputs[role] = chunks
        total_allowed = retriever.count_permitted_chunks(role)
        print(f"Role: {role.upper():<8} | Permitted pool: {total_allowed:>2} chunks | Returned: {len(chunks)}")
        for c in chunks:
            print(
                f"   [{c.source_id}] ({c.access_level:<8} | {c.match_type:<6}) {c.filename} | "
                f"{c.section} | sim={c.similarity:.3f} bm25={c.bm25_score:.2f} rrf={c.rrf_score:.4f}"
            )
    print("-" * 78)
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify RBAC-filtered ChromaDB hybrid retrieval.")
    parser.add_argument("--query", default="bonus", help="Search query to test across all 4 roles.")
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K, help="Max chunks per role.")
    parser.add_argument("--mode", default="hybrid", choices=("hybrid", "vector"))
    parser.add_argument(
        "--max-distance",
        type=float,
        default=DEFAULT_MAX_DISTANCE,
        help="Cosine distance cutoff for vector relevance (lower = stricter).",
    )
    args = parser.parse_args()

    verify_rbac_query(
        query=args.query,
        top_k=args.top_k,
        max_distance=args.max_distance,
        mode=args.mode,
    )


if __name__ == "__main__":
    main()
