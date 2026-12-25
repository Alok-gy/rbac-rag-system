r"""Document ingestion pipeline for the RBAC-Secured Enterprise RAG System.

Parses PDF, DOCX, and XLSX files from data/, chunks them cleanly (preserving
page/section/sheet metadata and repeating Excel headers per chunk), attaches
boolean RBAC flags in ChromaDB metadata, embeds with Gemini, and stores them
in a local persistent ChromaDB collection.

Usage:
    .\venv\Scripts\python.exe ingest.py
    .\venv\Scripts\python.exe ingest.py --no-reset
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import uuid
import zipfile
from functools import lru_cache
from pathlib import Path
from typing import Callable

import chromadb
import openpyxl
from docx import Document
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pypdf import PdfReader

load_dotenv()

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
CHROMA_DIR = BASE_DIR / "chroma_db"
COLLECTION_NAME = "enterprise_rag"
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".txt", ".md"}
MANIFEST_FILENAME = ".rbac_manifest.json"
APPROVAL_MANIFEST_FILENAME = ".approval_manifest.json"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_ZIP_UNCOMPRESSED_BYTES = 50 * 1024 * 1024  # 50 MB zip-bomb cap

DEFAULT_EMBED_MODEL = "gemini-embedding-001"
DEFAULT_CHUNK_SIZE = 900
DEFAULT_CHUNK_OVERLAP = 150
EMBED_BATCH_SIZE = 50

# Role-based access matrix stored directly as boolean ChromaDB metadata flags.
ROLE_FLAGS: dict[str, dict[str, bool | str]] = {
    "employee": {
        "role_employee": True,
        "role_hr": True,
        "role_finance": True,
        "role_admin": True,
        "access_level": "Employee",
    },
    "hr": {
        "role_employee": False,
        "role_hr": True,
        "role_finance": False,
        "role_admin": True,
        "access_level": "HR",
    },
    "finance": {
        "role_employee": False,
        "role_hr": False,
        "role_finance": True,
        "role_admin": True,
        "access_level": "Finance",
    },
    "admin": {
        "role_employee": False,
        "role_hr": False,
        "role_finance": False,
        "role_admin": True,
        "access_level": "Admin",
    },
}

# Explicit mapping for the 6 seeded enterprise files.
FILE_ROLE_OVERRIDES: dict[str, str] = {
    "employee_handbook.pdf": "employee",
    "it_onboarding_guide.docx": "employee",
    "hr_compensation_and_reviews.docx": "hr",
    "hr_employee_directory.xlsx": "hr",
    "finance_q4_report.pdf": "finance",
    "finance_bonus_and_payroll.xlsx": "finance",
}

EmbedFn = Callable[[list[str], str], list[list[float]]]


def get_role_flags(access_role: str) -> dict[str, bool | str]:
    """Return ChromaDB boolean RBAC flags for a given document access level."""
    key = access_role.strip().lower()
    if key not in ROLE_FLAGS:
        valid = ", ".join(ROLE_FLAGS.keys())
        raise ValueError(f"Unsupported access role '{access_role}'. Expected one of: {valid}")
    return dict(ROLE_FLAGS[key])


def load_rbac_manifest(data_dir: Path = DATA_DIR) -> dict[str, str]:
    """Load authoritative server-side filename -> access_role mappings."""
    manifest_path = data_dir / MANIFEST_FILENAME
    if not manifest_path.exists():
        return {}
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {str(k): str(v).lower() for k, v in data.items() if str(v).lower() in ROLE_FLAGS}
    except Exception:
        pass
    return {}


def save_rbac_manifest_entry(filename: str, access_role: str, data_dir: Path = DATA_DIR) -> None:
    """Persist authoritative access_role for an uploaded file so re-indexing never downgrades it."""
    role_key = access_role.strip().lower()
    if role_key not in ROLE_FLAGS:
        raise ValueError(f"Unsupported access role '{access_role}'.")
    data_dir.mkdir(parents=True, exist_ok=True)
    manifest = load_rbac_manifest(data_dir)
    manifest[filename] = role_key
    manifest_path = data_dir / MANIFEST_FILENAME
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")


def load_approval_manifest(data_dir: Path = DATA_DIR) -> dict[str, dict]:
    """Load persistent document approval & injection-scan records."""
    path = data_dir / APPROVAL_MANIFEST_FILENAME
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {str(k): dict(v) for k, v in data.items() if isinstance(v, dict)}
    except Exception:
        pass
    return {}


def get_approval_entry(filename: str, data_dir: Path = DATA_DIR) -> dict:
    """Return approval record for a filename (defaults to approved for legacy seeded docs)."""
    manifest = load_approval_manifest(data_dir)
    if filename in manifest:
        return manifest[filename]
    return {"status": "approved", "risk_level": "low", "findings": [], "uploaded_by": "system"}


def save_approval_entry(
    filename: str,
    status: str,
    *,
    risk_level: str = "low",
    findings: list[str] | None = None,
    uploaded_by: str = "",
    reviewed_by: str = "",
    data_dir: Path = DATA_DIR,
) -> dict:
    """Persist approval status ('pending' | 'approved' | 'rejected') and scan results."""
    status_norm = status.strip().lower()
    if status_norm not in {"pending", "approved", "rejected"}:
        raise ValueError(f"Invalid approval status '{status}'.")
    data_dir.mkdir(parents=True, exist_ok=True)
    manifest = load_approval_manifest(data_dir)
    prev = manifest.get(filename, {})
    entry = {
        "status": status_norm,
        "risk_level": risk_level or prev.get("risk_level", "low"),
        "findings": list(findings) if findings is not None else list(prev.get("findings", [])),
        "uploaded_by": uploaded_by or prev.get("uploaded_by", ""),
        "reviewed_by": reviewed_by or prev.get("reviewed_by", ""),
    }
    manifest[filename] = entry
    (data_dir / APPROVAL_MANIFEST_FILENAME).write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    return entry


def remove_approval_entry(filename: str, data_dir: Path = DATA_DIR) -> None:
    manifest = load_approval_manifest(data_dir)
    if filename in manifest:
        manifest.pop(filename, None)
        (data_dir / APPROVAL_MANIFEST_FILENAME).write_text(
            json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
        )


def scan_file_for_injections(file_path: Path) -> dict:
    """Extract text from a supported file and scan for hidden prompt injections."""
    from guardrails import scan_document_for_injections

    sections = parse_document(file_path)
    combined = "\n\n".join(text for _, text in sections)
    result = scan_document_for_injections(combined)
    return {
        "is_suspicious": result.is_suspicious,
        "risk_level": result.risk_level,
        "findings": result.findings,
    }


def validate_upload_bytes(filename: str, content: bytes) -> tuple[bool, str]:
    """Validate uploaded file size, magic bytes, archive safety, and text integrity."""
    if not content:
        return False, "Uploaded file is empty."
    if len(content) > MAX_UPLOAD_BYTES:
        mb = MAX_UPLOAD_BYTES // (1024 * 1024)
        return False, f"File exceeds maximum allowed size ({mb} MB)."

    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        return False, f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"

    if ext == ".pdf":
        if not content.startswith(b"%PDF-"):
            return False, "File signature does not match a valid PDF document."
    elif ext in {".docx", ".xlsx"}:
        if not content.startswith(b"PK\x03\x04"):
            return False, f"File signature does not match a valid {ext.upper().lstrip('.')} OOXML archive."
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                infos = zf.infolist()
                total_uncompressed = 0
                expected_prefix = "word/" if ext == ".docx" else "xl/"
                has_expected = False
                for info in infos:
                    if info.filename.startswith("/") or ".." in info.filename.split("/"):
                        return False, "Archive contains unsafe path traversal entries."
                    total_uncompressed += info.file_size
                    if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                        return False, "Archive uncompressed size exceeds safety limit (possible zip bomb)."
                    if info.filename.startswith(expected_prefix):
                        has_expected = True
                if not has_expected:
                    return False, f"Archive structure is not a valid {ext.upper().lstrip('.')} file."
        except zipfile.BadZipFile:
            return False, f"Uploaded {ext.upper().lstrip('.')} archive is corrupted."
    elif ext in {".txt", ".md"}:
        if b"\x00" in content:
            return False, "Binary content is not allowed in TXT/MD uploads."
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            return False, "TXT/MD files must be valid UTF-8 text."

    return True, "OK"


def save_uploaded_file_safely(
    original_name: str,
    content: bytes,
    access_role: str,
    data_dir: Path = DATA_DIR,
) -> Path:
    """Save a validated upload without overwriting existing files and record its RBAC role."""
    role_key = access_role.strip().lower()
    if role_key not in ROLE_FLAGS:
        raise ValueError(f"Unsupported access role '{access_role}'.")

    clean_name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(original_name).name).strip("._")
    ext = Path(clean_name).suffix.lower()
    stem = Path(clean_name).stem or "document"
    # Always enforce role prefix so even filename-based fallbacks match the assigned role.
    base_name = f"{role_key}_{stem}{ext}"

    data_dir.mkdir(parents=True, exist_ok=True)
    dest = data_dir / base_name
    if dest.exists():
        suffix = uuid.uuid4().hex[:8]
        dest = data_dir / f"{role_key}_{stem}_{suffix}{ext}"

    dest.write_bytes(content)
    save_rbac_manifest_entry(dest.name, role_key, data_dir=data_dir)
    return dest


def infer_access_role(file_path: Path) -> str:
    """Determine the access level of a file (manifest -> explicit map -> prefix -> least-privilege 'admin')."""
    manifest = load_rbac_manifest(file_path.parent)
    if file_path.name in manifest:
        return manifest[file_path.name]
    name = file_path.name.lower()
    if name in FILE_ROLE_OVERRIDES:
        return FILE_ROLE_OVERRIDES[name]
    for prefix in ("employee", "hr", "finance", "admin"):
        if name.startswith(f"{prefix}_") or name.startswith(f"{prefix}-"):
            return prefix
    print(f"[WARN] No role rule matched '{file_path.name}'; defaulting to least-privilege 'admin'.")
    return "admin"


def _normalize_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[str]:
    """Split text into overlapping chunks along natural boundaries."""
    cleaned = _normalize_whitespace(text)
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    total = len(cleaned)

    while start < total:
        end = min(start + chunk_size, total)
        if end < total:
            # Prefer breaking on paragraph, newline, or sentence boundary.
            window = cleaned[start:end]
            for sep in ("\n\n", "\n", ". ", "; ", " "):
                pos = window.rfind(sep)
                if pos >= int(chunk_size * 0.45):
                    end = start + pos + len(sep)
                    break

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= total:
            break
        next_start = max(end - overlap, start + 1)
        start = next_start

    return chunks


def parse_pdf(path: Path) -> list[tuple[str, str]]:
    """Extract (section_label, text) pairs from each page of a PDF."""
    reader = PdfReader(str(path))
    sections: list[tuple[str, str]] = []
    for idx, page in enumerate(reader.pages, start=1):
        text = _normalize_whitespace(page.extract_text() or "")
        if text:
            sections.append((f"Page {idx}", text))
    return sections


def parse_docx(path: Path) -> list[tuple[str, str]]:
    """Extract paragraphs (grouped by heading) and tables from a DOCX file."""
    from docx.oxml.text.paragraph import CT_P
    from docx.oxml.table import CT_Tbl
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(str(path))
    sections: list[tuple[str, str]] = []
    current_heading = "Document Overview"
    buffer: list[str] = []

    def _flush() -> None:
        combined = _normalize_whitespace("\n".join(buffer))
        if combined:
            sections.append((current_heading, combined))
        buffer.clear()

    # Iterate document body children in reading order (paragraphs + tables).
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            para = Paragraph(child, doc)
            text = para.text.strip()
            if not text:
                continue
            style_name = (para.style.name or "").lower() if para.style else ""
            if style_name.startswith("heading") or style_name == "title":
                _flush()
                current_heading = text
                buffer.append(text)
            else:
                buffer.append(text)
        elif isinstance(child, CT_Tbl):
            table = Table(child, doc)
            rows_text: list[str] = []
            for row in table.rows:
                cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                if any(cells):
                    rows_text.append(" | ".join(cells))
            if rows_text:
                buffer.append("\n".join(rows_text))

    _flush()
    return sections


def parse_xlsx(path: Path, max_rows_per_chunk: int = 8) -> list[tuple[str, str]]:
    """Extract Excel sheets into header-preserving row batches for crisp RAG retrieval."""
    wb = openpyxl.load_workbook(str(path), data_only=True)
    sections: list[tuple[str, str]] = []

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = [
            ["" if val is None else str(val).strip() for val in row]
            for row in ws.iter_rows(values_only=True)
        ]
        # Drop fully blank rows.
        rows = [r for r in rows if any(cell for cell in r)]
        if not rows:
            continue

        headers = rows[0]
        header_line = " | ".join(headers)
        data_rows = rows[1:]

        if not data_rows:
            sections.append((f"Sheet: {sheet_name}", f"Sheet: {sheet_name}\nColumns: {header_line}"))
            continue

        for start in range(0, len(data_rows), max_rows_per_chunk):
            batch = data_rows[start : start + max_rows_per_chunk]
            row_start = start + 2  # 1-indexed Excel row number (header is row 1)
            row_end = row_start + len(batch) - 1
            formatted_rows = []
            for r in batch:
                pairs = [
                    f"{headers[i]}: {r[i]}"
                    for i in range(min(len(headers), len(r)))
                    if headers[i] or r[i]
                ]
                formatted_rows.append("; ".join(pairs))

            body = (
                f"Document: {path.name} | Sheet: {sheet_name} (Rows {row_start}-{row_end})\n"
                f"Columns: {header_line}\n"
                + "\n".join(formatted_rows)
            )
            sections.append((f"Sheet: {sheet_name} (Rows {row_start}-{row_end})", body))

    return sections


def parse_text_file(path: Path) -> list[tuple[str, str]]:
    """Extract text from plain TXT or Markdown files."""
    raw = path.read_text(encoding="utf-8", errors="replace")
    cleaned = _normalize_whitespace(raw)
    return [("Document Body", cleaned)] if cleaned else []


def parse_document(path: Path) -> list[tuple[str, str]]:
    """Dispatch document parsing based on file extension."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return parse_pdf(path)
    if suffix == ".docx":
        return parse_docx(path)
    if suffix == ".xlsx":
        return parse_xlsx(path)
    if suffix in {".txt", ".md"}:
        return parse_text_file(path)
    raise ValueError(f"Unsupported file type: {path.suffix}")


@lru_cache(maxsize=2)
def _get_gemini_client(api_key: str) -> genai.Client:
    return genai.Client(api_key=api_key)


@lru_cache(maxsize=128)
def _embed_query_cached(api_key: str, model: str, text: str) -> tuple[float, ...]:
    """Cache normalized single-query embeddings in memory to skip repeat API calls."""
    client = _get_gemini_client(api_key)
    resp = client.models.embed_content(
        model=model,
        contents=[text],
        config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY"),
    )
    return tuple(resp.embeddings[0].values)


def gemini_embed_texts(texts: list[str], task_type: str = "RETRIEVAL_DOCUMENT") -> list[list[float]]:
    """Embed a list of texts using Google Gemini embeddings API."""
    if not texts:
        return []

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        raise RuntimeError(
            "GEMINI_API_KEY is not set. Copy .env.example to .env and add your key before running ingestion."
        )

    model = os.getenv("GEMINI_EMBEDDING_MODEL", DEFAULT_EMBED_MODEL).strip()
    if task_type == "RETRIEVAL_QUERY" and len(texts) == 1:
        normalized_q = (texts[0] or "").strip()
        if normalized_q:
            return [list(_embed_query_cached(api_key, model, normalized_q))]

    client = _get_gemini_client(api_key)
    all_vectors: list[list[float]] = []

    for i in range(0, len(texts), EMBED_BATCH_SIZE):
        batch = texts[i : i + EMBED_BATCH_SIZE]
        resp = client.models.embed_content(
            model=model,
            contents=batch,
            config=types.EmbedContentConfig(task_type=task_type),
        )
        all_vectors.extend([emb.values for emb in resp.embeddings])

    return all_vectors


def get_chroma_collection(
    chroma_dir: Path = CHROMA_DIR,
    collection_name: str = COLLECTION_NAME,
    reset: bool = False,
):
    """Open (or recreate) the persistent ChromaDB collection configured for cosine distance."""
    chroma_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(chroma_dir))
    if reset:
        try:
            client.delete_collection(collection_name)
        except Exception:
            pass
    return client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )


def _make_chunk_id(filename: str, chunk_index: int, text: str) -> str:
    digest = hashlib.sha1(f"{filename}:{chunk_index}:{text[:120]}".encode("utf-8")).hexdigest()[:12]
    stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", Path(filename).stem).strip("_")
    return f"{stem}_{chunk_index:03d}_{digest}"


def build_chunks_for_file(
    file_path: Path,
    access_role: str | None = None,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[dict]:
    """Parse and chunk a single file into ready-to-index records with RBAC metadata."""
    resolved_role = access_role or infer_access_role(file_path)
    rbac_flags = get_role_flags(resolved_role)
    sections = parse_document(file_path)

    records: list[dict] = []
    chunk_idx = 0
    for section_label, section_text in sections:
        # Spreadsheet batches are already pre-sized with repeated headers.
        if file_path.suffix.lower() == ".xlsx":
            pieces = [section_text]
        else:
            pieces = chunk_text(section_text, chunk_size=chunk_size, overlap=overlap)

        for piece in pieces:
            # Prefix text with source metadata so embeddings capture document & section context.
            enriched_text = f"[File: {file_path.name} | {section_label}]\n{piece}"
            metadata = {
                "filename": file_path.name,
                "file_type": file_path.suffix.lower().lstrip("."),
                "section": section_label,
                "chunk_index": chunk_idx,
                **rbac_flags,
            }
            records.append(
                {
                    "id": _make_chunk_id(file_path.name, chunk_idx, piece),
                    "text": enriched_text,
                    "metadata": metadata,
                }
            )
            chunk_idx += 1

    return records


def ingest_file(
    file_path: Path,
    access_role: str | None = None,
    collection=None,
    embed_fn: EmbedFn | None = None,
    chroma_dir: Path = CHROMA_DIR,
    collection_name: str = COLLECTION_NAME,
) -> int:
    """Ingest a single file (also reused by Streamlit live upload in Phase 5)."""
    target_collection = collection or get_chroma_collection(chroma_dir, collection_name, reset=False)
    records = build_chunks_for_file(file_path, access_role=access_role)
    if not records:
        return 0

    texts = [r["text"] for r in records]
    embed = embed_fn or gemini_embed_texts
    embeddings = embed(texts, "RETRIEVAL_DOCUMENT")

    target_collection.upsert(
        ids=[r["id"] for r in records],
        documents=texts,
        metadatas=[r["metadata"] for r in records],
        embeddings=embeddings,
    )
    return len(records)


def ingest_directory(
    data_dir: Path = DATA_DIR,
    chroma_dir: Path = CHROMA_DIR,
    collection_name: str = COLLECTION_NAME,
    reset: bool = True,
    embed_fn: EmbedFn | None = None,
) -> dict[str, int]:
    """Ingest all supported documents in data_dir into ChromaDB."""
    if not data_dir.exists():
        raise FileNotFoundError(f"Data directory not found: {data_dir}")

    files = sorted(p for p in data_dir.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS)
    if not files:
        raise FileNotFoundError(f"No supported documents ({', '.join(sorted(SUPPORTED_EXTENSIONS))}) in {data_dir}")

    counts: dict[str, int] = {}

    print(f"Ingesting {len(files)} files from '{data_dir}' into '{chroma_dir}' (collection='{collection_name}')...")
    approval_manifest = load_approval_manifest(data_dir)
    embed = embed_fn or gemini_embed_texts

    if reset:
        # Build and embed every approved document BEFORE deleting the live collection,
        # so a transient embedding error never leaves ChromaDB wiped/empty.
        staged: list[tuple[Path, str, list[dict], list[str], list[list[float]]]] = []
        for path in files:
            app_entry = approval_manifest.get(path.name, {})
            if app_entry.get("status") in {"pending", "rejected"}:
                print(f"  [SKIP   ] {path.name:<36} -> {app_entry['status']} (awaiting admin approval)")
                continue
            role = infer_access_role(path)
            records = build_chunks_for_file(path, access_role=role)
            if not records:
                counts[path.name] = 0
                print(f"  [{role.upper():<7}] {path.name:<36} -> 0 chunks")
                continue
            texts = [r["text"] for r in records]
            embeddings = embed(texts, "RETRIEVAL_DOCUMENT")
            staged.append((path, role, records, texts, embeddings))

        collection = get_chroma_collection(chroma_dir, collection_name, reset=True)
        for path, role, records, texts, embeddings in staged:
            collection.upsert(
                ids=[r["id"] for r in records],
                documents=texts,
                metadatas=[r["metadata"] for r in records],
                embeddings=embeddings,
            )
            counts[path.name] = len(records)
            print(f"  [{role.upper():<7}] {path.name:<36} -> {len(records)} chunks")
    else:
        collection = get_chroma_collection(chroma_dir, collection_name, reset=False)
        for path in files:
            app_entry = approval_manifest.get(path.name, {})
            if app_entry.get("status") in {"pending", "rejected"}:
                print(f"  [SKIP   ] {path.name:<36} -> {app_entry['status']} (awaiting admin approval)")
                continue
            role = infer_access_role(path)
            n_chunks = ingest_file(path, access_role=role, collection=collection, embed_fn=embed_fn)
            counts[path.name] = n_chunks
            print(f"  [{role.upper():<7}] {path.name:<36} -> {n_chunks} chunks")

    total = sum(counts.values())
    print(f"\nDone! Indexed {total} total chunks (collection count: {collection.count()}).")
    return counts


def _validate_safe_filename(filename: str, data_dir: Path = DATA_DIR) -> tuple[str, Path]:
    """Validate basename to strictly prevent path traversal outside data_dir."""
    raw = (filename or "").strip()
    if not raw or raw != Path(raw).name or "/" in raw or "\\" in raw or ".." in raw:
        raise ValueError("Invalid filename.")
    resolved = (data_dir / raw).resolve()
    if data_dir.resolve() not in resolved.parents:
        raise ValueError("Filename escapes data directory.")
    return raw, resolved


def remove_rbac_manifest_entry(filename: str, data_dir: Path = DATA_DIR) -> None:
    manifest = load_rbac_manifest(data_dir)
    if filename in manifest:
        manifest.pop(filename, None)
        manifest_path = data_dir / MANIFEST_FILENAME
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")


def delete_document(
    filename: str,
    data_dir: Path = DATA_DIR,
    chroma_dir: Path = CHROMA_DIR,
    collection_name: str = COLLECTION_NAME,
) -> dict:
    """Delete a document from disk, ChromaDB index, and RBAC manifest."""
    safe_name, target_path = _validate_safe_filename(filename, data_dir)
    file_deleted = False
    if target_path.exists() and target_path.is_file():
        target_path.unlink()
        file_deleted = True

    chunks_deleted = 0
    if chroma_dir.exists():
        col = get_chroma_collection(chroma_dir, collection_name, reset=False)
        existing = col.get(where={"filename": safe_name}, include=[])
        ids = existing.get("ids") or []
        if ids:
            col.delete(ids=ids)
            chunks_deleted = len(ids)

    remove_rbac_manifest_entry(safe_name, data_dir=data_dir)
    remove_approval_entry(safe_name, data_dir=data_dir)
    return {"filename": safe_name, "file_deleted": file_deleted, "chunks_deleted": chunks_deleted}


def approve_document(
    filename: str,
    action: str,
    *,
    reviewed_by: str = "",
    data_dir: Path = DATA_DIR,
    chroma_dir: Path = CHROMA_DIR,
    collection_name: str = COLLECTION_NAME,
    embed_fn: EmbedFn | None = None,
) -> dict:
    """Approve (index into ChromaDB) or reject (keep unsearchable) a pending document."""
    safe_name, target_path = _validate_safe_filename(filename, data_dir)
    if not target_path.exists():
        raise FileNotFoundError(f"Document '{safe_name}' not found.")

    act = (action or "").strip().lower()
    if act not in {"approve", "reject"}:
        raise ValueError("Action must be 'approve' or 'reject'.")

    role_key = infer_access_role(target_path)
    prev = get_approval_entry(safe_name, data_dir=data_dir)

    if act == "reject":
        chunks_removed = 0
        if chroma_dir.exists():
            col = get_chroma_collection(chroma_dir, collection_name, reset=False)
            existing = col.get(where={"filename": safe_name}, include=[])
            ids = existing.get("ids") or []
            if ids:
                col.delete(ids=ids)
                chunks_removed = len(ids)
        entry = save_approval_entry(
            safe_name,
            "rejected",
            risk_level=prev.get("risk_level", "low"),
            findings=prev.get("findings", []),
            uploaded_by=prev.get("uploaded_by", ""),
            reviewed_by=reviewed_by,
            data_dir=data_dir,
        )
        return {
            "filename": safe_name,
            "access_role": role_key,
            "approval_status": entry["status"],
            "chunk_count": 0,
            "chunks_removed": chunks_removed,
        }

    # Approve -> index strictly with its authoritative RBAC role.
    col = get_chroma_collection(chroma_dir, collection_name, reset=False)
    existing = col.get(where={"filename": safe_name}, include=[])
    old_ids = existing.get("ids") or []
    if old_ids:
        col.delete(ids=old_ids)
    n_chunks = ingest_file(
        file_path=target_path,
        access_role=role_key,
        collection=col,
        embed_fn=embed_fn,
    )
    entry = save_approval_entry(
        safe_name,
        "approved",
        risk_level=prev.get("risk_level", "low"),
        findings=prev.get("findings", []),
        uploaded_by=prev.get("uploaded_by", ""),
        reviewed_by=reviewed_by,
        data_dir=data_dir,
    )
    return {
        "filename": safe_name,
        "access_role": role_key,
        "approval_status": entry["status"],
        "chunk_count": n_chunks,
    }


def update_document_role(
    filename: str,
    new_role: str,
    data_dir: Path = DATA_DIR,
    chroma_dir: Path = CHROMA_DIR,
    collection_name: str = COLLECTION_NAME,
) -> dict:
    """Re-tag a document's RBAC clearance in manifest and ChromaDB metadata in-place."""
    safe_name, target_path = _validate_safe_filename(filename, data_dir)
    if not target_path.exists():
        raise FileNotFoundError(f"Document '{safe_name}' not found.")

    role_key = new_role.strip().lower()
    new_flags = get_role_flags(role_key)
    save_rbac_manifest_entry(safe_name, role_key, data_dir=data_dir)

    chunks_updated = 0
    if chroma_dir.exists():
        col = get_chroma_collection(chroma_dir, collection_name, reset=False)
        existing = col.get(where={"filename": safe_name}, include=["metadatas"])
        ids = existing.get("ids") or []
        metas = existing.get("metadatas") or []
        if ids:
            updated_metas = [{**dict(m), **new_flags} for m in metas]
            col.update(ids=ids, metadatas=updated_metas)
            chunks_updated = len(ids)

    return {
        "filename": safe_name,
        "access_role": role_key,
        "access_level": new_flags["access_level"],
        "chunks_updated": chunks_updated,
    }


def reindex_document(
    filename: str,
    data_dir: Path = DATA_DIR,
    chroma_dir: Path = CHROMA_DIR,
    collection_name: str = COLLECTION_NAME,
    embed_fn: EmbedFn | None = None,
) -> dict:
    """Delete stale chunks for one document and re-index it with its authoritative role.

    Refuses to index documents whose approval status is 'pending' or 'rejected'
    so re-indexing can never bypass the Admin approval quarantine gate.
    """
    safe_name, target_path = _validate_safe_filename(filename, data_dir)
    if not target_path.exists():
        raise FileNotFoundError(f"Document '{safe_name}' not found.")

    approval = get_approval_entry(safe_name, data_dir=data_dir)
    if approval.get("status") in {"pending", "rejected"}:
        raise ValueError(
            f"Cannot re-index '{safe_name}' while status is '{approval['status']}'. "
            "Approve the document first."
        )

    role_key = infer_access_role(target_path)
    col = get_chroma_collection(chroma_dir, collection_name, reset=False)
    existing = col.get(where={"filename": safe_name}, include=[])
    old_ids = existing.get("ids") or []
    if old_ids:
        col.delete(ids=old_ids)

    n_chunks = ingest_file(
        file_path=target_path,
        access_role=role_key,
        collection=col,
        embed_fn=embed_fn,
    )
    return {
        "filename": safe_name,
        "access_role": role_key,
        "removed_chunks": len(old_ids),
        "chunk_count": n_chunks,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest enterprise documents into ChromaDB with RBAC metadata.")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR, help="Directory containing source documents.")
    parser.add_argument("--chroma-dir", type=Path, default=CHROMA_DIR, help="Persistent ChromaDB directory.")
    parser.add_argument("--no-reset", action="store_true", help="Upsert into existing collection instead of resetting.")
    args = parser.parse_args()

    ingest_directory(
        data_dir=args.data_dir,
        chroma_dir=args.chroma_dir,
        reset=not args.no_reset,
    )


if __name__ == "__main__":
    main()
