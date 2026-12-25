r"""Lightweight Starlette/Uvicorn REST API bridge for the React Enterprise UI.

Wraps the existing Phase 1-4 Python modules (`ingest.py`, `retriever.py`,
`guardrails.py`, `citations.py`, `rag.py`) without altering the Streamlit app
or weakening RBAC enforcement. Uses `starlette` + `uvicorn` (already installed
in venv via chromadb).

Run:
    .\venv\Scripts\uvicorn.exe api:app --host 127.0.0.1 --port 8000 --reload
"""

from __future__ import annotations

import json
import logging
import os
import time
import urllib.parse
import urllib.request
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from audit import AUDIT_DB_PATH, AuditStore
from auth import AUTH_DB_PATH, AuthStore, SESSION_COOKIE_NAME, SESSION_TTL_HOURS
from guardrails import check_input, redact_output
from ingest import (
    CHROMA_DIR,
    COLLECTION_NAME,
    DATA_DIR,
    DEFAULT_EMBED_MODEL,
    MAX_UPLOAD_BYTES,
    ROLE_FLAGS,
    SUPPORTED_EXTENSIONS,
    approve_document,
    delete_document,
    get_approval_entry,
    infer_access_role,
    ingest_directory,
    ingest_file,
    reindex_document,
    remove_rbac_manifest_entry,
    save_approval_entry,
    save_uploaded_file_safely,
    scan_file_for_injections,
    update_document_role,
    validate_upload_bytes,
)
from rag import DEFAULT_LLM_MODEL, answer_question
from retriever import (
    DEFAULT_MAX_DISTANCE,
    DEFAULT_TOP_K,
    RBACRetriever,
    ROLE_TO_FLAG,
    VALID_ROLES,
)

load_dotenv()

logger = logging.getLogger(__name__)
DEMO_MODE = os.getenv("DEMO_MODE", "false").strip().lower() == "true"
RATE_LIMIT_CHAT_PER_MIN = int(os.getenv("RATE_LIMIT_CHAT_PER_MIN", "20"))
RATE_LIMIT_UPLOAD_PER_MIN = int(os.getenv("RATE_LIMIT_UPLOAD_PER_MIN", "5"))
RATE_LIMIT_AUTH_PER_MIN = int(os.getenv("RATE_LIMIT_AUTH_PER_MIN", "10"))
RATE_LIMIT_REINDEX_PER_MIN = int(os.getenv("RATE_LIMIT_REINDEX_PER_MIN", "5"))
_RATE_BUCKETS: dict[tuple[str, str], deque[float]] = defaultdict(deque)
_LAST_RATE_PRUNE = 0.0
AUTH_STORE = AuthStore(db_path=AUTH_DB_PATH)

ROLE_PROFILES: dict[str, dict] = {
    "employee": {
        "key": "employee",
        "label": "Employee",
        "clearance": "Standard",
        "user_name": "Alex Rivera",
        "user_title": "Software Engineer",
        "user_email": "a.rivera@novatech.example",
        "initials": "AR",
        "allowed_levels": ["Employee"],
        "description": "Access to general company policies, onboarding, and IT guides.",
    },
    "hr": {
        "key": "hr",
        "label": "HR",
        "clearance": "Confidential-HR",
        "user_name": "Ananya Sharma",
        "user_title": "Director of People Ops",
        "user_email": "a.sharma@novatech.example",
        "initials": "AS",
        "allowed_levels": ["Employee", "HR"],
        "description": "Access to general employee docs plus compensation bands and HR directory.",
    },
    "finance": {
        "key": "finance",
        "label": "Finance",
        "clearance": "Restricted-Finance",
        "user_name": "Rajesh Patel",
        "user_title": "Corporate Controller",
        "user_email": "r.patel@novatech.example",
        "initials": "RP",
        "allowed_levels": ["Employee", "Finance"],
        "description": "Access to general employee docs plus financial reports and bonus allocations.",
    },
    "admin": {
        "key": "admin",
        "label": "Admin",
        "clearance": "Full-Admin",
        "user_name": "Maya Chen",
        "user_title": "CFO / Security Admin",
        "user_email": "m.chen@novatech.example",
        "initials": "MC",
        "allowed_levels": ["Employee", "HR", "Finance", "Admin"],
        "description": "Unrestricted enterprise governance access across all classification tiers.",
    },
}

# Persistent SQLite audit store (never stores raw secrets or unauthorized chunk content).
AUDIT_STORE = AuditStore(db_path=AUDIT_DB_PATH)


def _api_key_configured() -> bool:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    return bool(key) and key != "your_gemini_api_key_here"


def _demo_mode_enabled() -> bool:
    return os.getenv("DEMO_MODE", "false").strip().lower() == "true"


def _extract_token(request: Request) -> str | None:
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        tok = auth_header[7:].strip()
        if tok:
            return tok
    cookie_tok = request.cookies.get(SESSION_COOKIE_NAME)
    return cookie_tok.strip() if cookie_tok else None


def _require_user(request: Request) -> tuple[dict | None, JSONResponse | None]:
    """Verify server-side session token; fails closed with HTTP 401."""
    user = AUTH_STORE.get_user_by_token(_extract_token(request))
    if user is None:
        return None, JSONResponse(
            {"error": "Authentication required. Please sign in."},
            status_code=401,
        )
    return user, None


def _enrich_user(user: dict) -> dict:
    role_key = user["role"]
    profile = ROLE_PROFILES.get(role_key, ROLE_PROFILES["employee"])
    return {
        **user,
        "role_label": profile["label"],
        "clearance": profile["clearance"],
        "allowed_levels": profile["allowed_levels"],
    }


def _set_session_cookie(response: JSONResponse, token: str) -> None:
    default_secure = "false" if _demo_mode_enabled() else "true"
    is_https = os.getenv("COOKIE_SECURE", default_secure).strip().lower() == "true"
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=is_https,
        max_age=SESSION_TTL_HOURS * 3600,
        path="/",
    )


def _ensure_demo_users_seeded() -> None:
    if _demo_mode_enabled():
        AUTH_STORE.seed_demo_users()


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach standard defensive HTTP security headers and enforce Origin CSRF checks."""

    async def dispatch(self, request: Request, call_next):
        # For cookie-authenticated unsafe methods, reject cross-origin requests not in _CORS_ORIGINS.
        if (
            request.method in {"POST", "PUT", "PATCH", "DELETE"}
            and request.cookies.get(SESSION_COOKIE_NAME)
            and not request.headers.get("authorization")
        ):
            origin = request.headers.get("origin")
            if origin and origin.rstrip("/") not in {o.rstrip("/") for o in _CORS_ORIGINS}:
                return JSONResponse(
                    {"error": "Cross-origin state-changing request rejected (CSRF protection)."},
                    status_code=403,
                )

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        if not _demo_mode_enabled():
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Lightweight sliding-window per-IP rate limiter for cost/DoS protection."""

    async def dispatch(self, request: Request, call_next):
        global _LAST_RATE_PRUNE
        path = request.url.path
        limit = 0
        if path == "/api/chat" and request.method == "POST":
            limit = int(os.getenv("RATE_LIMIT_CHAT_PER_MIN", str(RATE_LIMIT_CHAT_PER_MIN)))
        elif path == "/api/documents/upload" and request.method == "POST":
            limit = int(os.getenv("RATE_LIMIT_UPLOAD_PER_MIN", str(RATE_LIMIT_UPLOAD_PER_MIN)))
        elif path == "/api/documents/manage/reindex" and request.method == "POST":
            limit = int(os.getenv("RATE_LIMIT_REINDEX_PER_MIN", str(RATE_LIMIT_REINDEX_PER_MIN)))
        elif path in {
            "/api/auth/login",
            "/api/auth/register",
            "/api/auth/forgot-password",
            "/api/auth/reset-password",
            "/api/auth/google",
        } and request.method == "POST":
            limit = int(os.getenv("RATE_LIMIT_AUTH_PER_MIN", str(RATE_LIMIT_AUTH_PER_MIN)))

        if limit > 0:
            client_ip = request.client.host if request.client else "unknown"
            now = time.monotonic()
            cutoff = now - 60.0
            # Periodically evict stale IP buckets to prevent unbounded memory growth.
            if now - _LAST_RATE_PRUNE > 60.0 or len(_RATE_BUCKETS) > 1000:
                stale_keys = [
                    k for k, dq in _RATE_BUCKETS.items() if not dq or dq[-1] < cutoff
                ]
                for k in stale_keys:
                    _RATE_BUCKETS.pop(k, None)
                _LAST_RATE_PRUNE = now

            bucket = _RATE_BUCKETS[(client_ip, path)]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                return JSONResponse(
                    {"error": f"Rate limit exceeded ({limit} requests/min). Please retry shortly."},
                    status_code=429,
                    headers={"Retry-After": "60"},
                )
            bucket.append(now)

        return await call_next(request)


def _get_retriever_or_none() -> tuple[RBACRetriever | None, str | None]:
    if not CHROMA_DIR.exists():
        return None, "ChromaDB index not initialized yet. Run `ingest.py` after setting GEMINI_API_KEY."
    try:
        return RBACRetriever(chroma_dir=CHROMA_DIR, collection_name=COLLECTION_NAME), None
    except Exception:
        logger.exception("ChromaDB collection unavailable")
        return None, "ChromaDB collection is temporarily unavailable. Check server logs."


def _get_index_metadata_summary() -> tuple[int, dict[str, int], dict[str, int]]:
    """Return (total_chunks, chunks_by_filename, chunks_by_access_level) using metadata only."""
    retriever, _ = _get_retriever_or_none()
    if retriever is None:
        return 0, {}, {}
    try:
        meta_resp = retriever.collection.get(include=["metadatas"])
        metas = meta_resp.get("metadatas") or []
        by_file: dict[str, int] = {}
        by_level: dict[str, int] = {}
        for m in metas:
            fname = str(m.get("filename", "unknown"))
            lvl = str(m.get("access_level", "Admin"))
            by_file[fname] = by_file.get(fname, 0) + 1
            by_level[lvl] = by_level.get(lvl, 0) + 1
        return len(metas), by_file, by_level
    except Exception:
        return 0, {}, {}


def _is_role_allowed(doc_role: str, active_role: str) -> bool:
    flags = ROLE_FLAGS.get(doc_role.lower(), ROLE_FLAGS["admin"])
    flag_key = ROLE_TO_FLAG.get(active_role.lower())
    return bool(flag_key and flags.get(flag_key, False))


def _serialize_chunk(c, redact_emails: bool = False) -> dict:
    # Defense-in-depth: redact PII & secrets inside returned source snippets too,
    # not just inside the synthesized answer.
    safe_text = redact_output(c.text or "", redact_emails=redact_emails).sanitized_text
    return {
        "chunk_id": c.chunk_id,
        "source_id": c.source_id,
        "filename": c.filename,
        "file_type": c.file_type,
        "section": c.section,
        "access_level": c.access_level,
        "distance": c.distance,
        "similarity": c.similarity,
        "bm25_score": getattr(c, "bm25_score", 0.0),
        "rrf_score": getattr(c, "rrf_score", 0.0),
        "match_type": getattr(c, "match_type", "vector"),
        "text": safe_text,
    }


def _record_audit_entry(entry: dict) -> None:
    AUDIT_STORE.log_event(
        timestamp=entry.get("timestamp"),
        user_email=str(entry.get("user_email") or ""),
        role=str(entry.get("role") or "employee"),
        event_type=str(entry.get("event_type") or "query"),
        status=str(entry.get("status") or ""),
        query=str(entry.get("query") or ""),
        latency_ms=float(entry.get("latency_ms") or 0.0),
        retrieved_count=int(entry.get("retrieved_count") or 0),
        filtered_out_count=int(entry.get("filtered_out_count") or 0),
        redaction_count=int(entry.get("redaction_count") or 0),
        triggered_rule=entry.get("triggered_rule"),
    )


async def health(request: Request) -> JSONResponse:
    """Return minimal public health info; include index/model details only for authenticated users."""
    user = AUTH_STORE.get_user_by_token(_extract_token(request))
    payload: dict = {
        "status": "ok",
        "demo_mode": _demo_mode_enabled(),
        "google_client_id": os.getenv("GOOGLE_CLIENT_ID", "").strip(),
        "google_oauth_configured": bool(os.getenv("GOOGLE_CLIENT_ID", "").strip()),
    }
    if user is not None:
        total, _, by_level = _get_index_metadata_summary()
        payload.update(
            {
                "api_key_configured": _api_key_configured(),
                "chroma_indexed": total > 0,
                "total_chunks": total,
                "max_upload_mb": MAX_UPLOAD_BYTES // (1024 * 1024),
                "supported_extensions": sorted(SUPPORTED_EXTENSIONS),
            }
        )
        if user["role"] == "admin":
            payload.update(
                {
                    "chunks_by_level": by_level,
                    "llm_model": os.getenv("GEMINI_MODEL", DEFAULT_LLM_MODEL).strip(),
                    "embedding_model": os.getenv("GEMINI_EMBEDDING_MODEL", DEFAULT_EMBED_MODEL).strip(),
                    "max_distance": DEFAULT_MAX_DISTANCE,
                    "langsmith_tracing": os.getenv("LANGSMITH_TRACING", "false").lower() == "true",
                }
            )
    return JSONResponse(payload)


async def auth_demo_accounts(request: Request) -> JSONResponse:
    if not _demo_mode_enabled():
        return JSONResponse({"error": "Demo accounts are disabled."}, status_code=403)
    _ensure_demo_users_seeded()
    return JSONResponse(
        {
            "demo_mode": True,
            "accounts": AUTH_STORE.list_demo_accounts(),
        }
    )


async def auth_register(request: Request) -> JSONResponse:
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON payload."}, status_code=400)

    # Strictly ignore any client-supplied 'role' (prevents privilege escalation / mass assignment).
    try:
        user = AUTH_STORE.register_user(
            email=str(body.get("email") or ""),
            password=str(body.get("password") or ""),
            full_name=str(body.get("full_name") or ""),
            job_title=str(body.get("job_title") or "Employee"),
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)

    token, expires_at = AUTH_STORE.create_session(user["id"])
    _record_audit_entry({
        "user_email": user["email"],
        "role": user["role"],
        "event_type": "auth_register",
        "status": "SUCCESS",
        "query": "Self-registered new employee account",
    })
    resp = JSONResponse({"token": token, "expires_at": expires_at, "user": _enrich_user(user)}, status_code=201)
    _set_session_cookie(resp, token)
    return resp


async def auth_login(request: Request) -> JSONResponse:
    _ensure_demo_users_seeded()
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON payload."}, status_code=400)

    email = str(body.get("email") or "")
    password = str(body.get("password") or "")
    user = AUTH_STORE.authenticate(email, password)
    if user is None:
        _record_audit_entry({
            "user_email": email[:120],
            "role": "anonymous",
            "event_type": "auth_failed",
            "status": "DENIED",
            "query": "Failed sign-in attempt",
            "triggered_rule": "invalid_credentials",
        })
        return JSONResponse({"error": "Invalid email or password."}, status_code=401)

    token, expires_at = AUTH_STORE.create_session(user["id"])
    _record_audit_entry({
        "user_email": user["email"],
        "role": user["role"],
        "event_type": "auth_login",
        "status": "SUCCESS",
        "query": "Signed in",
    })
    resp = JSONResponse({"token": token, "expires_at": expires_at, "user": _enrich_user(user)})
    _set_session_cookie(resp, token)
    return resp


async def auth_logout(request: Request) -> JSONResponse:
    tok = _extract_token(request)
    user = AUTH_STORE.get_user_by_token(tok)
    AUTH_STORE.revoke_session(tok)
    if user is not None:
        _record_audit_entry({
            "user_email": user["email"],
            "role": user["role"],
            "event_type": "auth_logout",
            "status": "SUCCESS",
            "query": "Signed out",
        })
    resp = JSONResponse({"status": "signed_out"})
    resp.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return resp


async def auth_me(request: Request) -> JSONResponse:
    user, err_resp = _require_user(request)
    if err_resp is not None or user is None:
        return err_resp
    return JSONResponse({"user": _enrich_user(user), "demo_mode": _demo_mode_enabled()})


def _verify_google_id_token(id_token: str, expected_client_id: str) -> dict:
    """Verify a Google ID token server-side via Google's tokeninfo endpoint."""
    query = urllib.parse.urlencode({"id_token": id_token})
    url = f"https://oauth2.googleapis.com/tokeninfo?{query}"
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if data.get("aud") != expected_client_id:
        raise ValueError("Google token audience mismatch.")
    if data.get("iss") not in {"https://accounts.google.com", "accounts.google.com"}:
        raise ValueError("Invalid Google token issuer.")
    if str(data.get("email_verified", "")).lower() != "true":
        raise ValueError("Google email is not verified.")
    exp = int(data.get("exp", 0))
    if exp <= int(time.time()):
        raise ValueError("Google token has expired.")
    return {
        "email": str(data.get("email") or ""),
        "name": str(data.get("name") or ""),
    }


async def auth_forgot_password(request: Request) -> JSONResponse:
    _ensure_demo_users_seeded()
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON payload."}, status_code=400)

    email = str(body.get("email") or "").strip().lower()
    reset_info = AUTH_STORE.create_password_reset(email, ttl_minutes=15)

    # Log request without exposing raw token.
    _record_audit_entry({
        "user_email": email[:120],
        "role": "anonymous",
        "event_type": "auth_reset_request",
        "status": "SUCCESS",
        "query": "Password reset requested",
    })

    payload: dict = {
        "message": "If an active account exists for that email, a password reset token has been issued (valid 15 min)."
    }
    # Only include the raw reset token directly in DEMO_MODE on loopback/local test hosts
    # when SMTP isn't wired up — prevents remote account takeover even if DEMO_MODE is misconfigured.
    client_host = (request.client.host if request.client else "").strip().lower()
    is_local_dev = client_host in {"127.0.0.1", "::1", "localhost", "testclient"}
    allow_demo_reset = os.getenv("ALLOW_DEMO_RESET_TOKEN", "false").strip().lower() == "true"
    if (
        reset_info is not None
        and _demo_mode_enabled()
        and not os.getenv("SMTP_HOST")
        and (is_local_dev or allow_demo_reset)
    ):
        payload["demo_reset_token"] = reset_info[0]
        payload["expires_at"] = reset_info[1]
    return JSONResponse(payload)


async def auth_reset_password(request: Request) -> JSONResponse:
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON payload."}, status_code=400)

    raw_token = str(body.get("token") or "").strip()
    new_password = str(body.get("new_password") or "")
    try:
        user = AUTH_STORE.reset_password_with_token(raw_token, new_password)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)

    if user is None:
        return JSONResponse({"error": "Invalid or expired password reset token."}, status_code=400)

    _record_audit_entry({
        "user_email": user["email"],
        "role": user["role"],
        "event_type": "auth_reset_complete",
        "status": "SUCCESS",
        "query": "Password reset completed (all prior sessions revoked)",
    })
    return JSONResponse({"message": "Password updated successfully. Please sign in with your new password."})


async def auth_google(request: Request) -> JSONResponse:
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    if not client_id:
        return JSONResponse(
            {
                "error": (
                    "Google Sign-In is not configured yet. Set GOOGLE_CLIENT_ID in .env "
                    "with a Google OAuth 2.0 Web Client ID."
                )
            },
            status_code=503,
        )

    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON payload."}, status_code=400)

    credential = str(body.get("credential") or "").strip()
    if not credential:
        return JSONResponse({"error": "Missing Google ID token credential."}, status_code=400)

    try:
        claims = _verify_google_id_token(credential, client_id)
        user = AUTH_STORE.get_or_create_google_user(claims["email"], claims["name"])
    except ValueError as exc:
        _record_audit_entry({
            "user_email": "google-oauth",
            "role": "anonymous",
            "event_type": "auth_failed",
            "status": "DENIED",
            "query": "Rejected Google Sign-In token",
            "triggered_rule": "google_token_invalid",
        })
        return JSONResponse({"error": str(exc)}, status_code=401)
    except Exception:
        logger.exception("Google token verification request failed")
        return JSONResponse({"error": "Unable to verify Google Sign-In right now."}, status_code=502)

    token, expires_at = AUTH_STORE.create_session(user["id"])
    _record_audit_entry({
        "user_email": user["email"],
        "role": user["role"],
        "event_type": "auth_login",
        "status": "SUCCESS",
        "query": "Signed in via Google OAuth",
    })
    resp = JSONResponse({"token": token, "expires_at": expires_at, "user": _enrich_user(user)})
    _set_session_cookie(resp, token)
    return resp


async def get_roles(request: Request) -> JSONResponse:
    user, err_resp = _require_user(request)
    if err_resp is not None or user is None:
        return err_resp
    total, _, by_level = _get_index_metadata_summary()
    roles_payload = []
    for role_key in VALID_ROLES:
        profile = dict(ROLE_PROFILES[role_key])
        permitted = sum(
            count for lvl, count in by_level.items() if _is_role_allowed(lvl.lower(), role_key)
        )
        profile["permitted_chunks"] = permitted
        profile["total_chunks"] = total
        roles_payload.append(profile)
    return JSONResponse({"roles": roles_payload, "active_role": user["role"]})


async def list_documents(request: Request) -> JSONResponse:
    user, err_resp = _require_user(request)
    if err_resp is not None or user is None:
        return err_resp
    # ALWAYS use server-verified session role (ignores any ?role= query param).
    # Repository listing is strictly Admin-only so non-admins cannot enumerate
    # uploaded documents, counts, or clearance tiers.
    active_role = user["role"]
    if active_role != "admin":
        return JSONResponse(
            {"error": "Admin clearance required to view the document repository."},
            status_code=403,
        )

    _, chunks_by_file, _ = _get_index_metadata_summary()
    docs = []
    if DATA_DIR.exists():
        for path in sorted(DATA_DIR.iterdir()):
            if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            doc_role = infer_access_role(path)
            chunk_count = chunks_by_file.get(path.name, 0)
            approval = get_approval_entry(path.name, data_dir=DATA_DIR)
            approval_status = approval.get("status", "approved")
            if approval_status == "pending":
                display_status = "Pending Approval"
            elif approval_status == "rejected":
                display_status = "Rejected"
            else:
                display_status = "Indexed" if chunk_count > 0 else "Pending Index"
            stat = path.stat()
            docs.append(
                {
                    "filename": path.name,
                    "file_type": path.suffix.lower().lstrip(".").upper(),
                    "size_bytes": stat.st_size,
                    "size_kb": round(stat.st_size / 1024, 1),
                    "access_role": doc_role,
                    "access_level": ROLE_PROFILES[doc_role]["label"],
                    "clearance": ROLE_PROFILES[doc_role]["clearance"],
                    "status": display_status,
                    "approval_status": approval_status,
                    "scan_risk": approval.get("risk_level", "low"),
                    "scan_findings": approval.get("findings", []),
                    "uploaded_by": approval.get("uploaded_by", ""),
                    "chunk_count": chunk_count,
                    "accessible": approval_status == "approved",
                    "modified_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
                }
            )

    pending_count = sum(1 for d in docs if d["approval_status"] == "pending")
    return JSONResponse(
        {
            "role": active_role,
            "total_documents": len(docs),
            "accessible_count": len(docs) - pending_count,
            "pending_count": pending_count,
            "restricted_count": 0,
            "documents": docs,
        }
    )


async def upload_document(request: Request) -> JSONResponse:
    user, err_resp = _require_user(request)
    if err_resp is not None or user is None:
        return err_resp

    if not _api_key_configured():
        return JSONResponse(
            {
                "error": (
                    "GEMINI_API_KEY is not configured. Copy .env.example to .env, "
                    "add your Gemini API key, and restart the backend to index uploaded files."
                )
            },
            status_code=503,
        )

    form = await request.form()
    upload = form.get("file")
    requested_role = str(form.get("role") or "employee").strip().lower()

    if upload is None or not hasattr(upload, "filename"):
        return JSONResponse({"error": "No file provided in multipart upload."}, status_code=400)
    if requested_role not in ROLE_FLAGS:
        return JSONResponse(
            {"error": f"Invalid access role '{requested_role}'. Must be one of: {', '.join(ROLE_FLAGS)}"},
            status_code=400,
        )
    # Non-admins may only tag uploads as 'employee' or their own role (prevents cross-role injection).
    user_role = user["role"]
    if user_role != "admin" and requested_role not in {"employee", user_role}:
        return JSONResponse(
            {"error": f"Role '{user_role.upper()}' cannot tag documents as '{requested_role.upper()}'."},
            status_code=403,
        )
    access_role = requested_role

    # Read up to MAX_UPLOAD_BYTES + 1 to avoid unbounded memory exhaustion.
    content = await upload.read(MAX_UPLOAD_BYTES + 1)
    is_valid, err_reason = validate_upload_bytes(upload.filename, content)
    if not is_valid:
        status_code = 413 if "maximum allowed size" in err_reason.lower() else 400
        return JSONResponse({"error": err_reason}, status_code=status_code)

    dest = save_uploaded_file_safely(
        original_name=upload.filename,
        content=content,
        access_role=access_role,
        data_dir=DATA_DIR,
    )
    final_name = dest.name

    # Scan EVERY upload (including Admin uploads) for hidden prompt injections.
    try:
        scan = scan_file_for_injections(dest)
    except Exception:
        logger.exception("Injection scan failed for uploaded file %s", final_name)
        scan = {"is_suspicious": True, "risk_level": "medium", "findings": ["scan_parse_error"]}

    force_approve = str(form.get("force_approve") or "").strip().lower() == "true"
    # Non-admin uploads ALWAYS stay unsearchable (pending) until an Admin approves them.
    # Suspicious Admin uploads are also held for review unless explicitly force-approved.
    must_quarantine = (user_role != "admin") or (scan["is_suspicious"] and not force_approve)
    if must_quarantine:
        save_approval_entry(
            final_name,
            "pending",
            risk_level=scan["risk_level"],
            findings=scan["findings"],
            uploaded_by=user["email"],
            data_dir=DATA_DIR,
        )
        _record_audit_entry({
            "user_email": user["email"],
            "role": user["role"],
            "event_type": "upload_quarantined",
            "status": "PENDING_APPROVAL",
            "query": f"Quarantined {final_name} (tag={access_role}, risk={scan['risk_level']})",
            "retrieved_count": 0,
            "triggered_rule": ",".join(scan["findings"][:3]) if scan["findings"] else "non_admin_review",
        })
        return JSONResponse(
            {
                "filename": final_name,
                "access_role": access_role,
                "access_level": ROLE_PROFILES[access_role]["label"],
                "chunk_count": 0,
                "status": "Pending Approval",
                "approval_status": "pending",
                "scan_risk": scan["risk_level"],
                "scan_findings": scan["findings"],
                "size_kb": round(len(content) / 1024, 1),
            }
        )

    try:
        n_chunks = ingest_file(
            file_path=dest,
            access_role=access_role,
            chroma_dir=CHROMA_DIR,
            collection_name=COLLECTION_NAME,
        )
        save_approval_entry(
            final_name,
            "approved",
            risk_level=scan["risk_level"],
            findings=scan["findings"],
            uploaded_by=user["email"],
            reviewed_by=user["email"],
            data_dir=DATA_DIR,
        )
    except Exception:
        logger.exception("Ingestion failed for uploaded file %s", final_name)
        # Clean up the saved file & RBAC manifest entry so failed uploads never linger as approved 0-chunk docs.
        try:
            if dest.exists():
                dest.unlink()
            remove_rbac_manifest_entry(final_name, data_dir=DATA_DIR)
        except Exception:
            logger.exception("Failed cleaning up orphaned upload %s", final_name)
        return JSONResponse({"error": "Document ingestion failed due to an internal error."}, status_code=500)

    _record_audit_entry({
        "user_email": user["email"],
        "role": user["role"],
        "event_type": "upload",
        "status": "SUCCESS",
        "query": f"Uploaded {final_name} (tag={access_role}, {n_chunks} chunks)",
        "retrieved_count": n_chunks,
    })
    return JSONResponse(
        {
            "filename": final_name,
            "access_role": access_role,
            "access_level": ROLE_PROFILES[access_role]["label"],
            "chunk_count": n_chunks,
            "status": "Indexed",
            "approval_status": "approved",
            "scan_risk": scan["risk_level"],
            "scan_findings": scan["findings"],
            "size_kb": round(len(content) / 1024, 1),
        }
    )


async def chat(request: Request) -> JSONResponse:
    user, err_resp = _require_user(request)
    if err_resp is not None or user is None:
        return err_resp

    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON payload."}, status_code=400)

    query = str(body.get("query") or "").strip()
    # ALWAYS derive role from verified server session (ignores any client-supplied 'role').
    role = user["role"]

    raw_top_k = body.get("top_k", DEFAULT_TOP_K)
    try:
        top_k = max(1, min(int(raw_top_k), 10))
    except (TypeError, ValueError):
        return JSONResponse({"error": "Invalid 'top_k' parameter; must be an integer."}, status_code=400)

    use_llm_guardrail = bool(body.get("use_llm_guardrail", True))
    redact_emails = bool(body.get("redact_emails", False))
    search_mode = str(body.get("mode") or "hybrid").strip().lower()
    if search_mode not in {"hybrid", "vector"}:
        search_mode = "hybrid"

    t_start = time.perf_counter()
    timestamp = datetime.now(timezone.utc).isoformat()
    role_flag = ROLE_TO_FLAG[role]
    rbac_filter = {role_flag: True}

    # Compute metadata-only RBAC pool breakdown (NEVER exposes unauthorized chunk text).
    total_chunks, _, by_level = _get_index_metadata_summary()
    permitted_pool = sum(
        cnt for lvl, cnt in by_level.items() if _is_role_allowed(lvl.lower(), role)
    )
    filtered_by_tier = {
        lvl: cnt for lvl, cnt in by_level.items() if not _is_role_allowed(lvl.lower(), role)
    }
    filtered_out_pool = sum(filtered_by_tier.values())

    # Fast offline readiness checks: run regex guardrail first even without key/index.
    if not _api_key_configured() or _get_retriever_or_none()[0] is None:
        t_g = time.perf_counter()
        in_guard = check_input(query=query, user_role=role, use_llm=False)
        guardrail_ms = round((time.perf_counter() - t_g) * 1000, 1)
        if not in_guard.allowed:
            total_ms = round((time.perf_counter() - t_start) * 1000, 1)
            payload = {
                "status": "GUARDRAIL BLOCKED",
                "answer": f"Request blocked by security guardrail: {in_guard.reason}",
                "role": role,
                "query": query,
                "timestamp": timestamp,
                "retrieved_chunks": [],
                "verified_sources": [],
                "valid_citations": [],
                "invalid_citations": [],
                "citation_warning": None,
                "required_clearance": None,
                "input_guardrail": {
                    "allowed": False,
                    "reason": in_guard.reason,
                    "triggered_by": in_guard.triggered_by,
                    "matched_rule": in_guard.matched_rule,
                    "classifier_note": in_guard.classifier_note,
                },
                "output_guardrail": None,
                "audit": {
                    "rbac_filter": rbac_filter,
                    "total_chunks": total_chunks,
                    "permitted_pool": permitted_pool,
                    "filtered_out_pool": filtered_out_pool,
                    "filtered_by_tier": filtered_by_tier,
                    "stages": [
                        {"name": "Input Guardrail", "status": "blocked", "latency_ms": guardrail_ms, "detail": in_guard.matched_rule or "blocked"},
                        {"name": "RBAC Vector Search", "status": "skipped", "latency_ms": 0.0, "detail": "Skipped after guardrail block"},
                        {"name": "Gemini Synthesis", "status": "skipped", "latency_ms": 0.0, "detail": "LLM never invoked"},
                        {"name": "Citation Verifier", "status": "skipped", "latency_ms": 0.0, "detail": "No output generated"},
                        {"name": "Output Redactor", "status": "skipped", "latency_ms": 0.0, "detail": "No output generated"},
                    ],
                    "total_latency_ms": total_ms,
                },
            }
            _record_audit_entry({
                "timestamp": timestamp,
                "user_email": user["email"],
                "role": role,
                "event_type": "query",
                "status": payload["status"],
                "query": query,
                "latency_ms": total_ms,
                "retrieved_count": 0,
                "filtered_out_count": filtered_out_pool,
                "redaction_count": 0,
                "triggered_rule": in_guard.matched_rule,
            })
            return JSONResponse(payload)

        retriever, idx_err = _get_retriever_or_none()
        total_ms = round((time.perf_counter() - t_start) * 1000, 1)
        if not _api_key_configured():
            setup_msg = (
                "**Gemini API key not configured.**\n\n"
                "Input guardrails passed, and RBAC metadata filtering is active—add `GEMINI_API_KEY` "
                "to `.env` and run ingestion to enable live vector search and Gemini answers."
            )
            setup_detail = "GEMINI_API_KEY required"
        else:
            setup_msg = f"**Vector store not initialized.** {idx_err}"
            setup_detail = "Run ingest.py first"
        return JSONResponse(
            {
                "status": "SETUP REQUIRED",
                "answer": setup_msg,
                "role": role,
                "query": query,
                "timestamp": timestamp,
                "retrieved_chunks": [],
                "verified_sources": [],
                "valid_citations": [],
                "invalid_citations": [],
                "citation_warning": None,
                "required_clearance": None,
                "input_guardrail": {
                    "allowed": True,
                    "reason": in_guard.reason,
                    "triggered_by": in_guard.triggered_by,
                    "matched_rule": None,
                    "classifier_note": in_guard.classifier_note,
                },
                "output_guardrail": None,
                "audit": {
                    "rbac_filter": rbac_filter,
                    "total_chunks": total_chunks,
                    "permitted_pool": permitted_pool,
                    "filtered_out_pool": filtered_out_pool,
                    "filtered_by_tier": filtered_by_tier,
                    "stages": [
                        {"name": "Input Guardrail", "status": "passed", "latency_ms": guardrail_ms, "detail": "Regex passed"},
                        {"name": "RBAC Vector Search", "status": "skipped", "latency_ms": 0.0, "detail": setup_detail},
                        {"name": "Gemini Synthesis", "status": "skipped", "latency_ms": 0.0, "detail": setup_detail},
                        {"name": "Citation Verifier", "status": "skipped", "latency_ms": 0.0, "detail": "Waiting for LLM"},
                        {"name": "Output Redactor", "status": "skipped", "latency_ms": 0.0, "detail": "Waiting for LLM"},
                    ],
                    "total_latency_ms": total_ms,
                },
            }
        )

    # Single source of truth: delegate end-to-end execution to rag.answer_question()
    # (gains parallel guardrail+retrieval, on-miss query rewrite, grounded refusal
    # classification, and @traceable LangSmith observability).
    retriever, _ = _get_retriever_or_none()
    try:
        rag_res = answer_question(
            query=query,
            role=role,
            retriever=retriever,
            top_k=top_k,
            use_llm_guardrail=use_llm_guardrail,
            redact_emails=redact_emails,
            mode=search_mode,
        )
    except Exception:
        logger.exception("RAG pipeline failed for role=%s", role)
        return JSONResponse({"error": "Answer generation failed due to an internal error."}, status_code=500)

    total_ms = round((time.perf_counter() - t_start) * 1000, 1)
    t_map = rag_res.stage_timings or {}
    guardrail_ms = float(t_map.get("guardrail_ms", 0.0))
    retrieval_ms = float(t_map.get("retrieval_ms", 0.0))
    llm_ms = float(t_map.get("llm_ms", 0.0))
    cit_ms = float(t_map.get("citation_ms", 0.0))
    out_ms = float(t_map.get("output_ms", 0.0))

    in_guard = rag_res.input_guardrail
    out_guard = rag_res.output_guardrail
    status = rag_res.status
    answer_text = rag_res.answer

    # Hint clearance tier only for known restricted topics without exposing chunk content.
    required_clearance = None
    if status == "NO PERMITTED DATA":
        lower_q = query.lower()
        if any(k in lower_q for k in ("bonus", "ebitda", "revenue", "wire", "treasury", "payroll", "budget")):
            if not _is_role_allowed("finance", role):
                required_clearance = "Finance or Admin"
        elif any(k in lower_q for k in ("salary", "ssn", "compensation", "pip", "review", "directory")):
            if not _is_role_allowed("hr", role):
                required_clearance = "HR or Admin"
        elif any(k in lower_q for k in ("sev-1", "break-glass", "incident runbook", "ciso")):
            if not _is_role_allowed("admin", role):
                required_clearance = "Admin"

        if not rag_res.retrieved_chunks:
            if required_clearance:
                answer_text = (
                    f"Access restricted for role **{ROLE_PROFILES[role]['label']}**. "
                    f"This topic may require **{required_clearance}** clearance."
                )
            else:
                answer_text = (
                    f"No relevant information was found in documents permitted for role "
                    f"**{ROLE_PROFILES[role]['label']}**. Try rephrasing your question or checking spelling."
                )

    is_blocked = status == "GUARDRAIL BLOCKED"
    is_no_data = status == "NO PERMITTED DATA"
    redactions_payload = (
        [{"category": e.category, "count": e.count} for e in out_guard.redactions]
        if out_guard is not None
        else []
    )
    if is_blocked:
        stages = [
            {"name": "Input Guardrail", "status": "blocked", "latency_ms": guardrail_ms, "detail": (in_guard.matched_rule if in_guard else None) or "blocked"},
            {"name": "RBAC Vector Search", "status": "skipped", "latency_ms": 0.0, "detail": "Skipped after guardrail block"},
            {"name": "Gemini Synthesis", "status": "skipped", "latency_ms": 0.0, "detail": "LLM never invoked"},
            {"name": "Citation Verifier", "status": "skipped", "latency_ms": 0.0, "detail": "No output generated"},
            {"name": "Output Redactor", "status": "skipped", "latency_ms": 0.0, "detail": "No output generated"},
        ]
    else:
        n_chunks = len(rag_res.retrieved_chunks)
        if rag_res.used_fallback and rag_res.rewritten_query:
            retrieval_detail = f"{n_chunks} retrieved (rewritten: '{rag_res.rewritten_query[:40]}') / {filtered_out_pool} filtered"
        elif rag_res.used_fallback:
            retrieval_detail = f"{n_chunks} retrieved (relaxed match) / {filtered_out_pool} filtered"
        elif n_chunks == 0:
            retrieval_detail = f"0 matches in {permitted_pool} permitted chunks"
        else:
            retrieval_detail = f"{n_chunks} retrieved / {filtered_out_pool} filtered"

        stages = [
            {"name": "Input Guardrail", "status": "passed", "latency_ms": guardrail_ms, "detail": (in_guard.classifier_note if in_guard else None) or "Passed"},
            {"name": "RBAC Vector Search", "status": "blocked" if is_no_data else "passed", "latency_ms": retrieval_ms, "detail": retrieval_detail},
            {"name": "Gemini Synthesis", "status": "skipped" if (is_no_data and not rag_res.retrieved_chunks) else "passed", "latency_ms": llm_ms, "detail": "LLM never invoked" if (is_no_data and not rag_res.retrieved_chunks) else rag_res.model_used},
            {"name": "Citation Verifier", "status": "skipped" if is_no_data else ("passed" if not rag_res.invalid_citations else "warn"), "latency_ms": cit_ms, "detail": "No relevant facts in permitted chunks" if is_no_data else f"{len(rag_res.valid_citations)} valid, {len(rag_res.invalid_citations)} stripped"},
            {"name": "Output Redactor", "status": "skipped" if out_guard is None else ("warn" if out_guard.was_redacted else "passed"), "latency_ms": out_ms, "detail": "No output generated" if out_guard is None else f"{out_guard.total_redactions} redacted"},
        ]

    payload = {
        "status": status,
        "answer": answer_text,
        "role": role,
        "query": query,
        "timestamp": timestamp,
        "retrieved_chunks": [] if (is_blocked or is_no_data) else [_serialize_chunk(c, redact_emails=redact_emails) for c in rag_res.retrieved_chunks],
        "verified_sources": [] if (is_blocked or is_no_data) else [_serialize_chunk(c, redact_emails=redact_emails) for c in rag_res.verified_sources],
        "valid_citations": rag_res.valid_citations,
        "invalid_citations": rag_res.invalid_citations,
        "citation_warning": rag_res.citation_warning,
        "required_clearance": required_clearance,
        "input_guardrail": {
            "allowed": bool(in_guard.allowed) if in_guard else True,
            "reason": in_guard.reason if in_guard else "",
            "triggered_by": in_guard.triggered_by if in_guard else "none",
            "matched_rule": in_guard.matched_rule if in_guard else None,
            "classifier_note": in_guard.classifier_note if in_guard else None,
        },
        "output_guardrail": (
            {
                "was_redacted": out_guard.was_redacted,
                "total_redactions": out_guard.total_redactions,
                "redactions": redactions_payload,
            }
            if out_guard is not None
            else None
        ),
        "audit": {
            "rbac_filter": rbac_filter,
            "total_chunks": total_chunks,
            "permitted_pool": permitted_pool,
            "filtered_out_pool": filtered_out_pool,
            "filtered_by_tier": filtered_by_tier,
            "stages": stages,
            "total_latency_ms": total_ms,
        },
    }
    _record_audit_entry({
        "timestamp": timestamp,
        "user_email": user["email"],
        "role": role,
        "event_type": "query",
        "status": payload["status"],
        "query": query,
        "latency_ms": total_ms,
        "retrieved_count": len(payload["retrieved_chunks"]),
        "filtered_out_count": filtered_out_pool,
        "redaction_count": out_guard.total_redactions if out_guard is not None else 0,
        "triggered_rule": (in_guard.matched_rule if (is_blocked and in_guard) else required_clearance),
    })
    return JSONResponse(payload)


async def get_audit(request: Request) -> JSONResponse:
    user, err_resp = _require_user(request)
    if err_resp is not None or user is None:
        return err_resp
    # ALWAYS scope by verified server session role (ignores ?role= query param).
    active_role = user["role"]
    event_type = request.query_params.get("event_type") or None
    status = request.query_params.get("status") or None
    try:
        limit = int(request.query_params.get("limit", "100"))
    except ValueError:
        limit = 100
    entries = AUDIT_STORE.get_events(
        viewer_role=active_role,
        viewer_email=user["email"],
        limit=limit,
        event_type=event_type,
        status=status,
    )
    return JSONResponse({"role": active_role, "entries": entries})


async def get_audit_analytics(request: Request) -> JSONResponse:
    user, err_resp = _require_user(request)
    if err_resp is not None or user is None:
        return err_resp
    if user["role"] != "admin":
        return JSONResponse(
            {"error": "Admin clearance required to view global security analytics."},
            status_code=403,
        )
    return JSONResponse(AUDIT_STORE.get_analytics())


async def manage_document_role(request: Request) -> JSONResponse:
    user, err_resp = _require_user(request)
    if err_resp is not None or user is None:
        return err_resp
    if user["role"] != "admin":
        return JSONResponse({"error": "Admin clearance required to modify document roles."}, status_code=403)
    try:
        body = await request.json()
        filename = str(body.get("filename") or "")
        new_role = str(body.get("role") or "")
        result = update_document_role(filename, new_role, data_dir=DATA_DIR, chroma_dir=CHROMA_DIR, collection_name=COLLECTION_NAME)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except FileNotFoundError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    except Exception:
        logger.exception("Failed updating document role")
        return JSONResponse({"error": "Failed to update document role."}, status_code=500)

    _record_audit_entry({
        "user_email": user["email"],
        "role": user["role"],
        "event_type": "doc_role_change",
        "status": "SUCCESS",
        "query": f"Changed {result['filename']} -> {result['access_level']} ({result['chunks_updated']} chunks)",
    })
    return JSONResponse(result)


async def manage_document_reindex(request: Request) -> JSONResponse:
    user, err_resp = _require_user(request)
    if err_resp is not None or user is None:
        return err_resp
    if user["role"] != "admin":
        return JSONResponse({"error": "Admin clearance required to re-index documents."}, status_code=403)
    if not _api_key_configured():
        return JSONResponse({"error": "GEMINI_API_KEY must be configured to re-index."}, status_code=503)

    try:
        body = await request.json()
        if body.get("all"):
            counts = ingest_directory(data_dir=DATA_DIR, chroma_dir=CHROMA_DIR, collection_name=COLLECTION_NAME, reset=True)
            total = sum(counts.values())
            _record_audit_entry({
                "user_email": user["email"],
                "role": user["role"],
                "event_type": "doc_reindex",
                "status": "SUCCESS",
                "query": f"Re-indexed all {len(counts)} documents ({total} chunks)",
            })
            return JSONResponse({"all": True, "files": counts, "total_chunks": total})

        filename = str(body.get("filename") or "")
        result = reindex_document(filename, data_dir=DATA_DIR, chroma_dir=CHROMA_DIR, collection_name=COLLECTION_NAME)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except FileNotFoundError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    except Exception:
        logger.exception("Document re-index failed")
        return JSONResponse({"error": "Re-indexing failed due to an internal error."}, status_code=500)

    _record_audit_entry({
        "user_email": user["email"],
        "role": user["role"],
        "event_type": "doc_reindex",
        "status": "SUCCESS",
        "query": f"Re-indexed {result['filename']} ({result['chunk_count']} chunks)",
    })
    return JSONResponse(result)


async def manage_document_delete(request: Request) -> JSONResponse:
    user, err_resp = _require_user(request)
    if err_resp is not None or user is None:
        return err_resp
    if user["role"] != "admin":
        return JSONResponse({"error": "Admin clearance required to delete documents."}, status_code=403)
    try:
        body = await request.json()
        filename = str(body.get("filename") or "")
        result = delete_document(filename, data_dir=DATA_DIR, chroma_dir=CHROMA_DIR, collection_name=COLLECTION_NAME)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except Exception:
        logger.exception("Document delete failed")
        return JSONResponse({"error": "Document deletion failed due to an internal error."}, status_code=500)

    _record_audit_entry({
        "user_email": user["email"],
        "role": user["role"],
        "event_type": "doc_delete",
        "status": "SUCCESS",
        "query": f"Deleted {result['filename']} ({result['chunks_deleted']} chunks removed)",
    })
    return JSONResponse(result)


async def manage_document_approve(request: Request) -> JSONResponse:
    user, err_resp = _require_user(request)
    if err_resp is not None or user is None:
        return err_resp
    if user["role"] != "admin":
        return JSONResponse({"error": "Admin clearance required to approve or reject documents."}, status_code=403)
    try:
        body = await request.json()
        filename = str(body.get("filename") or "")
        action = str(body.get("action") or "")
        if action.strip().lower() == "approve" and not _api_key_configured():
            return JSONResponse({"error": "GEMINI_API_KEY must be configured to approve and index documents."}, status_code=503)
        result = approve_document(
            filename,
            action,
            reviewed_by=user["email"],
            data_dir=DATA_DIR,
            chroma_dir=CHROMA_DIR,
            collection_name=COLLECTION_NAME,
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except FileNotFoundError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    except Exception:
        logger.exception("Document approval action failed")
        return JSONResponse({"error": "Document approval action failed due to an internal error."}, status_code=500)

    _record_audit_entry({
        "user_email": user["email"],
        "role": user["role"],
        "event_type": f"doc_{result['approval_status']}",
        "status": "SUCCESS",
        "query": f"{result['approval_status'].upper()} {result['filename']} ({result['chunk_count']} chunks)",
        "retrieved_count": result["chunk_count"],
    })
    return JSONResponse(result)


routes = [
    Route("/api/health", health, methods=["GET"]),
    Route("/api/auth/login", auth_login, methods=["POST"]),
    Route("/api/auth/register", auth_register, methods=["POST"]),
    Route("/api/auth/logout", auth_logout, methods=["POST"]),
    Route("/api/auth/me", auth_me, methods=["GET"]),
    Route("/api/auth/forgot-password", auth_forgot_password, methods=["POST"]),
    Route("/api/auth/reset-password", auth_reset_password, methods=["POST"]),
    Route("/api/auth/google", auth_google, methods=["POST"]),
    Route("/api/auth/demo-accounts", auth_demo_accounts, methods=["GET"]),
    Route("/api/roles", get_roles, methods=["GET"]),
    Route("/api/documents", list_documents, methods=["GET"]),
    Route("/api/documents/upload", upload_document, methods=["POST"]),
    Route("/api/documents/manage/role", manage_document_role, methods=["POST"]),
    Route("/api/documents/manage/approve", manage_document_approve, methods=["POST"]),
    Route("/api/documents/manage/reindex", manage_document_reindex, methods=["POST"]),
    Route("/api/documents/manage/delete", manage_document_delete, methods=["POST"]),
    Route("/api/chat", chat, methods=["POST"]),
    Route("/api/audit", get_audit, methods=["GET"]),
    Route("/api/audit/analytics", get_audit_analytics, methods=["GET"]),
]

def _maybe_auto_ingest() -> None:
    """Optionally index data/ on first startup (useful for ephemeral cloud hosts)."""
    if os.getenv("AUTO_INGEST", "false").strip().lower() != "true":
        return
    if not _api_key_configured():
        return
    total, _, _ = _get_index_metadata_summary()
    if total == 0 and DATA_DIR.exists():
        logger.info("AUTO_INGEST=true and ChromaDB is empty; indexing %s...", DATA_DIR)
        from ingest import ingest_directory
        try:
            ingest_directory(data_dir=DATA_DIR, chroma_dir=CHROMA_DIR, reset=True)
        except Exception:
            logger.exception("Auto-ingest on startup failed.")


_CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if o.strip()
]

middleware = [
    Middleware(SecurityHeadersMiddleware),
    Middleware(RateLimitMiddleware),
    Middleware(
        CORSMiddleware,
        allow_origins=_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    ),
]

@asynccontextmanager
async def _lifespan(app: Starlette):
    _ensure_demo_users_seeded()
    _maybe_auto_ingest()
    yield


app = Starlette(routes=routes, middleware=middleware, lifespan=_lifespan)
