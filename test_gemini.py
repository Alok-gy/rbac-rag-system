"""Quick smoke test for Google Gemini API (generation + embeddings)."""

import os
import sys

from dotenv import load_dotenv
from google import genai


def main() -> int:
    load_dotenv()

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        print("[SKIP/ACTION REQUIRED] GEMINI_API_KEY is not set.")
        print("  1. Copy .env.example to .env")
        print("  2. Paste your Google Gemini API key into GEMINI_API_KEY=...")
        print("  3. Re-run: .\\venv\\Scripts\\python.exe test_gemini.py")
        return 1

    llm_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    embed_model = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001").strip()

    client = genai.Client(api_key=api_key)

    print(f"Testing LLM generation with model: {llm_model}")
    gen_resp = client.models.generate_content(
        model=llm_model,
        contents="Reply with exactly: GEMINI_OK",
    )
    gen_text = (gen_resp.text or "").strip()
    print(f"  Response: {gen_text}")

    print(f"Testing embeddings with model: {embed_model}")
    emb_resp = client.models.embed_content(
        model=embed_model,
        contents="NovaTech Solutions RBAC RAG smoke test",
    )
    vector = emb_resp.embeddings[0].values
    print(f"  Embedding dimension: {len(vector)}")
    print(f"  Sample values: {[round(v, 4) for v in vector[:4]]}")

    if "GEMINI_OK" in gen_text and len(vector) > 0:
        print("\n[PASS] Gemini API smoke test succeeded!")
        return 0

    print("\n[WARN] Unexpected response; inspect output above.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
