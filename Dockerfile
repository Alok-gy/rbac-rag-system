FROM python:3.12-slim

# Non-root user required by Hugging Face Spaces (uid 1000)
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    AUTO_INGEST=true \
    GEMINI_MODEL=gemini-3.5-flash-lite \
    GEMINI_EMBEDDING_MODEL=gemini-embedding-001 \
    RETRIEVER_MAX_DISTANCE=0.34 \
    CORS_ORIGINS="https://rbac-rag-system.vercel.app,http://localhost:5173,http://127.0.0.1:5173" \
    DEMO_MODE=true

WORKDIR $HOME/app

# Install Python dependencies first for better layer caching
COPY --chown=user requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy backend source and sample enterprise documents (never copy .env!)
COPY --chown=user auth.py audit.py api.py ingest.py retriever.py guardrails.py citations.py rag.py eval.py eval_dataset.json ./
COPY --chown=user data ./data

# Ensure writable directories exist for runtime ingestion/uploads
RUN mkdir -p $HOME/app/chroma_db $HOME/app/data

EXPOSE 7860

CMD ["sh", "-c", "uvicorn api:app --host 0.0.0.0 --port ${PORT:-7860}"]
