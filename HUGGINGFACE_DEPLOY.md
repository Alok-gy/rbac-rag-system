# Deploy Backend (`api.py`) on Hugging Face Spaces + Frontend on Vercel

Free, **no credit card required**, ~4 minutes total.

## Step 1: Create a Free Docker Space on Hugging Face
1. Go to **https://huggingface.co/new-space** (create a free account if needed).
2. Fill in:
   - **Space name:** `novatech-rbac-rag-api`
   - **Select the Space SDK:** **Docker** → choose **Blank**
   - **Space hardware:** **CPU basic • 2 vCPU • 16 GB • Free**
   - **Visibility:** Public (or Private)
3. Click **Create Space**.

## Step 2: Upload the Backend Files to Your Space
In your new Hugging Face Space → **Files** tab → **Add file → Upload files**, upload these exact items from your repo (or push via `git` to your Space URL):
- `Dockerfile`
- `.dockerignore`
- `requirements.txt`
- `api.py`, `ingest.py`, `retriever.py`, `guardrails.py`, `citations.py`, `rag.py`, `eval.py`, `eval_dataset.json`
- `data/` folder (all 6 sample files)

In your Space's `README.md`, keep the top YAML header and make sure it includes `app_port: 7860`:
```yaml
---
title: NovaTech RBAC RAG API
emoji: 🔐
colorFrom: indigo
colorTo: green
sdk: docker
app_port: 7860
---
```

## Step 3: Add Your Secrets in Hugging Face Space
Go to your Space → **Settings → Variables and secrets**:
1. **New secret:**
   - Name: `GEMINI_API_KEY`
   - Value: *(your rotated Google Gemini API key)*
2. **New variable:**
   - Name: `CORS_ORIGINS`
   - Value: `https://<your-vercel-app>.vercel.app` *(exact Vercel URL, no trailing slash)*
   - *(Optional during testing: add both `http://localhost:5173,https://<your-vercel-app>.vercel.app`)*

Hugging Face automatically builds and starts your container on port `7860`!
`AUTO_INGEST=true` automatically indexes all 6 files in `data/` into ChromaDB on startup.

## Step 4: Copy Your Backend URL into Vercel
Your Space API URL follows this exact format (click **⋮ → Embed this Space** to copy the direct URL):
```text
https://<your-hf-username>-novatech-rbac-rag-api.hf.space
```
Verify it works by opening:
```text
https://<your-hf-username>-novatech-rbac-rag-api.hf.space/api/health
```
You should see `"api_key_configured": true` and `"chroma_indexed": true`.

Then in **Vercel** → your project → **Settings → Environment Variables**:
- **Key:** `VITE_API_URL`
- **Value:** `https://<your-hf-username>-novatech-rbac-rag-api.hf.space/api` *(don't forget `/api`!)*
- Click **Save** → go to **Deployments** → **Redeploy**.

Done! Your **React dark-mode dashboard on Vercel** is now talking live to your **RBAC-Secured Python + ChromaDB + Gemini API on Hugging Face Spaces**—100% free, zero credit card.

> **Security reminder:** Rotate your Gemini key before sharing publicly, and set `DEMO_MODE=false` + real authentication before hosting real company data.
