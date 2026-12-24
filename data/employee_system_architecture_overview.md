# NovaTech Cloud Platform — System Architecture Overview

**Document ID:** `DOC-ARCH-2026`
**Owner:** Platform Engineering
**Classification:** Employee (Internal — General Access)
**Last Updated:** December 2026

---

## 1. High-Level Architecture

NovaTech's internal enterprise knowledge platform follows a **layered, zero-trust microservice architecture** designed for low latency, strict Role-Based Access Control (RBAC), and verifiable AI grounding.

```text
Client (React SPA / Streamlit)
  -> API Gateway (TLS 1.3, Rate Limiting, Security Headers, Origin CSRF Checks)
    -> Authentication Service (SQLite + scrypt + SHA-256 revocable sessions)
    -> Input Security Guardrail (Unicode NFKC normalization + regex + Gemini classifier)
    -> RBAC Hybrid Retriever (ChromaDB vector filter + BM25 RRF + fuzzy typo correction)
    -> Grounded LLM Layer (Google Gemini, temperature 0.1, [S#] citations)
    -> Citation Verifier & Output PII Redactor
    -> Persistent SQLite Audit Store
```

## 2. Core Components & Responsibilities

- **Frontend Layer:** React 19 + Vite + Tailwind CSS dark-mode SPA. Non-admin users only see the Chat Workspace and a blind Upload modal; Admins additionally get dedicated `Documents` and `Analytics` pages.
- **API & Middleware Layer:** Starlette/Uvicorn REST API enforcing HTTP `401` authentication gates, sliding-window per-IP rate limiting (`429`), strict CORS allowlisting, and defensive headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`).
- **Vector & Hybrid Retrieval Layer:** Persistent ChromaDB index storing 3072-dimensional `gemini-embedding-001` vectors. Every chunk carries boolean RBAC metadata flags (`role_employee`, `role_hr`, `role_finance`, `role_admin`). Hybrid mode combines cosine similarity with BM25Okapi keyword scoring via Reciprocal Rank Fusion (`RRF_K=60`).
- **Typo & Paraphrase Handling:** On retrieval miss, an RBAC-scoped fuzzy token matcher (`difflib`) corrects typos using only the vocabulary of already permitted chunks. If no chunks still pass the strict threshold (`0.34`), an on-miss Gemini query rewriter cleans the raw query and retries with a relaxed cutoff (`0.46`).
- **Observability:** Optional LangSmith `@traceable` decorators capture end-to-end latency, retrieval metadata, and evaluation runs.

## 3. Reliability, Backup & Disaster Recovery

- **Recovery Time Objective (RTO):** 45 minutes for full API + vector index restoration.
- **Recovery Point Objective (RPO):** 15 minutes for SQLite auth and audit databases; nightly snapshots for uploaded document storage.
- **Target Availability (SLA):** 99.9% uptime during business hours (Monday–Friday, 06:00–22:00 UTC).
- **Backup Retention:** Daily encrypted backups retained for 30 days; monthly compliance archives retained for 1 year.

## 4. Network & Deployment Topology

- **Primary Runtime:** Single-region containerized deployment (non-root UID `1000`, Python 3.12-slim) served via Uvicorn on port `7860` or `8000`.
- **Frontend Hosting:** Static Vite production build deployed over HTTPS CDN with strict `CORS_ORIGINS`.
- **Secrets Management:** API keys (`GEMINI_API_KEY`, `GOOGLE_CLIENT_ID`, `LANGSMITH_API_KEY`) are injected exclusively through runtime environment variables and never committed to source control.
