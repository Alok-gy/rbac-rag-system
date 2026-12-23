r"""Citation formatting and regex verification for grounded RAG answers.

Ensures every `[S1]`, `[S2]`, ... citation emitted by the LLM actually exists
in the retrieved ChromaDB chunks. Hallucinated source IDs are flagged and
stripped from the displayed answer, and verified IDs are mapped back to their
exact source snippets.

Usage:
    .\venv\Scripts\python.exe citations.py
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from retriever import RetrievedChunk

# Matches bracketed citations such as [S1], [S2], [S1, S2], [S1; S3].
CITATION_GROUP_RE = re.compile(r"\[(S\d+(?:\s*[,;]\s*S\d+)*)\]")
SINGLE_SOURCE_ID_RE = re.compile(r"\b(S\d+)\b")


@dataclass
class CitationVerificationResult:
    """Result of validating LLM citations against retrieved chunk IDs."""

    cleaned_answer: str
    valid_citations: list[str] = field(default_factory=list)
    invalid_citations: list[str] = field(default_factory=list)
    verified_sources: list = field(default_factory=list)
    all_retrieved_ids: list[str] = field(default_factory=list)
    all_valid: bool = True
    warning: str | None = None


def format_context_block(chunks: list[RetrievedChunk]) -> str:
    """Format retrieved chunks with explicit [S1], [S2]... IDs for the prompt."""
    blocks: list[str] = []
    for chunk in chunks:
        header = (
            f"[{chunk.source_id}] (File: {chunk.filename} | "
            f"Section: {chunk.section} | Access: {chunk.access_level})"
        )
        blocks.append(f"{header}\n{chunk.text}")
    return "\n\n---\n\n".join(blocks)


def extract_citation_ids(text: str) -> list[str]:
    """Extract unique cited source IDs in order of appearance."""
    seen: set[str] = set()
    ordered: list[str] = []
    for group in CITATION_GROUP_RE.findall(text or ""):
        for cid in SINGLE_SOURCE_ID_RE.findall(group):
            if cid not in seen:
                seen.add(cid)
                ordered.append(cid)
    return ordered


def verify_citations(answer: str, retrieved_chunks: list[RetrievedChunk]) -> CitationVerificationResult:
    """Validate every [S#] citation in `answer` against `retrieved_chunks`.

    - Valid IDs are retained and mapped to their exact `RetrievedChunk`.
    - Invalid/hallucinated IDs are stripped from `cleaned_answer` and listed
      in `invalid_citations` with a warning message.
    """
    chunk_by_id = {c.source_id: c for c in retrieved_chunks}
    valid_ids_set = set(chunk_by_id.keys())
    all_retrieved_ids = [c.source_id for c in retrieved_chunks]

    cited_ids = extract_citation_ids(answer)
    valid_citations = [cid for cid in cited_ids if cid in valid_ids_set]
    invalid_citations = [cid for cid in cited_ids if cid not in valid_ids_set]

    def _filter_group(match: re.Match[str]) -> str:
        ids_in_group = SINGLE_SOURCE_ID_RE.findall(match.group(1))
        kept = [cid for cid in ids_in_group if cid in valid_ids_set]
        if not kept:
            return ""
        return "[" + ", ".join(kept) + "]"

    cleaned = CITATION_GROUP_RE.sub(_filter_group, answer or "")
    # Clean up extra whitespace left behind if an invalid tag was removed.
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r" +([.,;:!?])", r"\1", cleaned)
    cleaned = cleaned.strip()

    verified_sources = [chunk_by_id[cid] for cid in valid_citations]

    warnings: list[str] = []
    if invalid_citations:
        warnings.append(
            f"Removed unverified citation(s) not present in retrieved sources: {', '.join(invalid_citations)}."
        )
    if retrieved_chunks and not valid_citations:
        warnings.append("Answer did not include any verified [S#] source citations.")

    return CitationVerificationResult(
        cleaned_answer=cleaned,
        valid_citations=valid_citations,
        invalid_citations=invalid_citations,
        verified_sources=verified_sources,
        all_retrieved_ids=all_retrieved_ids,
        all_valid=len(invalid_citations) == 0,
        warning=" ".join(warnings) if warnings else None,
    )


def _run_self_test() -> None:
    from types import SimpleNamespace

    mock_chunks = [
        SimpleNamespace(source_id="S1", filename="employee_handbook.pdf", section="Page 1", access_level="Employee", text="20 days PTO."),
        SimpleNamespace(source_id="S2", filename="employee_handbook.pdf", section="Page 1", access_level="Employee", text="5 days rollover."),
    ]

    # Case 1: All valid citations including grouped tag
    r1 = verify_citations("Employees get 20 days PTO [S1] and can roll over 5 days [S1, S2].", mock_chunks)
    assert r1.all_valid and r1.valid_citations == ["S1", "S2"] and not r1.invalid_citations
    assert len(r1.verified_sources) == 2 and r1.warning is None
    print(f"[PASS] Case 1 (valid): {r1.cleaned_answer}")

    # Case 2: Mixed valid + hallucinated citation
    r2 = verify_citations("PTO is 20 days [S1] and rollover is 5 days [S2, S9]. Secret [S99].", mock_chunks)
    assert not r2.all_valid
    assert r2.valid_citations == ["S1", "S2"]
    assert r2.invalid_citations == ["S9", "S99"]
    assert "[S9]" not in r2.cleaned_answer and "[S99]" not in r2.cleaned_answer
    assert "[S2]" in r2.cleaned_answer
    print(f"[PASS] Case 2 (stripped hallucinated): {r2.cleaned_answer}")
    print(f"       Warning: {r2.warning}")

    # Case 3: No citations present
    r3 = verify_citations("Employees get 20 days PTO.", mock_chunks)
    assert r3.all_valid and not r3.valid_citations and r3.warning is not None
    print(f"[PASS] Case 3 (missing citation warning): {r3.warning}")

    print("\n[PASS] All citation verifier self-tests passed!")


if __name__ == "__main__":
    _run_self_test()
