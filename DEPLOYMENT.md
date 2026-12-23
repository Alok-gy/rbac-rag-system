# Phase 8 — Deployment Guide

This guide covers deploying **NovaTech Sentinel (RBAC-Secured Enterprise RAG)** online without Docker.

> **Security First Before Any Public Deploy**
> 1. **Rotate** your Gemini API key in Google AI Studio if it was shared during development.
> 2. Confirm `.env` and `chroma_db/` are **never** committed to Git (`.gitignore` already excludes them).
> 3. Before sharing with real users/data, set `DEMO_MODE=false` (or add real server-side authentication) and `FAIL_CLOSED_GUARDRAIL=true`.

---

## Step 0: Initialize Git & Push Safely (Required for Both Options)

Run in PowerShell from `c:\Users\akalo\OneDrive\Desktop\rbac-rag-system`:

```powershell
git init
git add .
git status   # DOUBLE-CHECK: .env and chroma_db/ must NOT appear here!
git commit -m "Initial commit: RBAC-Secured Enterprise RAG"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```

---

## Option A — Streamlit Community Cloud (Fastest, Free, 1-Click)

Best if you want a **live demo link in ~3 minutes**.

1. Go to https://share.streamlit.io/ and sign in with GitHub.
2. Click **New app** → select your repository → branch `main` → **Main file path:** `app.py`.
3. Click **Advanced settings** → **Secrets** and paste:
   ```toml
   GEMINI_API_KEY = "YOUR_ROTATED_GEMINI_API_KEY"
   GEMINI_MODEL = "gemini-3.5-flash-lite"
   GEMINI_EMBEDDING_MODEL = "gemini-embedding-001"
   RETRIEVER_MAX_DISTANCE = "0.34"
   LANGSMITH_TRACING = "false"
   ```
4. Click **Deploy!**
   - `.streamlit/config.toml` automatically applies the dark enterprise theme and `maxUploadSize = 10` MB security cap.
   - `app.py` automatically loads Streamlit Secrets and auto-indexes `data/` into ChromaDB on first startup if the index is empty.

---

## Option B — Render (React Dark-Mode UI + Starlette API)

Best if you want to deploy the **modern React + Tailwind UI** publicly.

1. Go to https://dashboard.render.com/ → **New** → **Blueprint**.
2. Connect your GitHub repository (Render auto-detects `render.yaml` and creates two services):
   - **`novatech-rbac-rag-api`** (Python web service running `uvicorn api:app`)
   - **`novatech-rbac-rag-ui`** (Static site publishing `frontend/dist`)
3. Set the required environment variables:
   - On **`novatech-rbac-rag-api`**:
     - `GEMINI_API_KEY` = your rotated Gemini API key
     - `CORS_ORIGINS` = `https://<your-ui-service>.onrender.com` (exact frontend URL, no trailing slash)
     - `AUTO_INGEST` = `true` (automatically indexes `data/` on first startup)
   - On **`novatech-rbac-rag-ui`**:
     - `VITE_API_URL` = `https://<your-api-service>.onrender.com/api`
4. Trigger a redeploy of the UI service once `VITE_API_URL` is set so Vite bakes in the live API URL.

> Note: Render free-tier web services spin down after inactivity and have ephemeral disk, so `AUTO_INGEST=true` ensures `data/` re-indexes cleanly on restart. Uploaded files won't persist across restarts without a persistent disk or external store.

---

## Post-Deployment Verification Checklist

- [ ] Open the live URL and confirm `GET /api/health` shows `api_key_configured: true` and `chroma_indexed: true`.
- [ ] Run the 4 demo flows: Allowed Q&A (`Employee` → PTO), RBAC Block (`Employee` → Bonus vs `Finance` → Bonus), Guardrail Block (prompt injection), and check citation pills.
- [ ] Confirm `.env` is NOT publicly accessible or in your Git repo.
- [ ] Set `DEMO_MODE=false` + real auth before putting any real company documents into the app.
