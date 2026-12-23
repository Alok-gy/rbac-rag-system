r"""RBAC-filtered ChromaDB retriever for the Enterprise RAG System.

Enforces role permissions INSIDE the ChromaDB vector search query using
boolean metadata flags (`role_employee`, `role_hr`, `role_finance`, `role_admin`).
Unauthorized documents are NEVER retrieved or placed into the LLM prompt.

Usage:
    .\venv\Scripts\python.exe retriever.py
    .\venv\Scripts\python.exe retriever.py --query "bonus" --max-distance 0.55
"""

from __future__ import annotations

import argparse
import os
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


class RBACRetriever:
    """Queries ChromaDB with mandatory server-side RBAC metadata filtering."""

    def __init__(
        self,
        chroma_dir: Path = CHROMA_DIR,
        collection_name: str = COLLECTION_NAME,
        embed_fn: QueryEmbedFn | None = None,
        max_distance: float | None = DEFAULT_MAX_DISTANCE,
    ) -> None:
        self.chroma_dir = Path(chroma_dir)
        self.collection_name = collection_name
        self.embed_fn = embed_fn or gemini_embed_texts
        self.max_distance = max_distance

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
    ) -> list[RetrievedChunk]:
        """Retrieve only chunks the given role is permitted to access.

        RBAC is applied directly inside `collection.query(..., where={flag: True})`.
        Irrelevant matches beyond `max_distance` are dropped so unauthorized topic
        queries (e.g. Employee asking about "bonus") return 0 chunks instead of
        unrelated filler documents.
        """
        cleaned_query = (query or "").strip()
        if not cleaned_query:
            return []

        normalized_role = self.normalize_role(role)
        role_flag = ROLE_TO_FLAG[normalized_role]
        where_clause = {role_flag: True}
        threshold = self.max_distance if max_distance is None else max_distance

        query_embedding = self.embed_fn([cleaned_query], "RETRIEVAL_QUERY")[0]

        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_clause,
            include=["documents", "metadatas", "distances"],
        )

        ids = (results.get("ids") or [[]])[0]
        docs = (results.get("documents") or [[]])[0]
        metas = (results.get("metadatas") or [[]])[0]
        dists = (results.get("distances") or [[]])[0]

        chunks: list[RetrievedChunk] = []
        for chunk_id, doc, meta, dist in zip(ids, docs, metas, dists):
            # Defense-in-depth: double-check the returned metadata matches the role flag.
            if meta.get(role_flag) is not True:
                continue
            if threshold is not None and dist > threshold:
                continue

            similarity = round(max(0.0, 1.0 - float(dist)), 4)
            source_id = f"S{len(chunks) + 1}"
            chunks.append(
                RetrievedChunk(
                    chunk_id=chunk_id,
                    source_id=source_id,
                    text=doc,
                    filename=str(meta.get("filename", "unknown")),
                    file_type=str(meta.get("file_type", "unknown")),
                    section=str(meta.get("section", "General")),
                    access_level=str(meta.get("access_level", "Unknown")),
                    distance=round(float(dist), 4),
                    similarity=similarity,
                    metadata=dict(meta),
                )
            )

        return chunks

    def count_permitted_chunks(self, role: str) -> int:
        """Return total number of indexed chunks accessible by the given role."""
        where_clause = self.get_role_filter(role)
        result = self.collection.get(where=where_clause, include=[])
        return len(result.get("ids") or [])


def verify_rbac_query(
    query: str = "bonus",
    top_k: int = DEFAULT_TOP_K,
    max_distance: float | None = DEFAULT_MAX_DISTANCE,
    chroma_dir: Path = CHROMA_DIR,
    embed_fn: QueryEmbedFn | None = None,
) -> dict[str, list[RetrievedChunk]]:
    """Run the same query across all 4 roles and print a clean RBAC verification matrix."""
    retriever = RBACRetriever(
        chroma_dir=chroma_dir,
        embed_fn=embed_fn,
        max_distance=max_distance,
    )

    print(f"RBAC Verification for query: {query!r} (max_distance={max_distance})")
    print("-" * 72)
    outputs: dict[str, list[RetrievedChunk]] = {}
    for role in VALID_ROLES:
        chunks = retriever.retrieve(query=query, role=role, top_k=top_k)
        outputs[role] = chunks
        total_allowed = retriever.count_permitted_chunks(role)
        print(f"Role: {role.upper():<8} | Permitted pool: {total_allowed:>2} chunks | Returned: {len(chunks)}")
        for c in chunks:
            print(
                f"   [{c.source_id}] ({c.access_level:<8}) {c.filename} | "
                f"{c.section} | sim={c.similarity:.3f} dist={c.distance:.3f}"
            )
    print("-" * 72)
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify RBAC-filtered ChromaDB retrieval.")
    parser.add_argument("--query", default="bonus", help="Search query to test across all 4 roles.")
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K, help="Max chunks per role.")
    parser.add_argument(
        "--max-distance",
        type=float,
        default=DEFAULT_MAX_DISTANCE,
        help="Cosine distance cutoff for relevance (lower = stricter).",
    )
    args = parser.parse_args()

    verify_rbac_query(
        query=args.query,
        top_k=args.top_k,
        max_distance=args.max_distance,
    )


if __name__ == "__main__":
    main()
