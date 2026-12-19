# ---------- Backend: FastAPI + FAISS + BM25 + FlashRank ----------
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/app/data \
    INDEX_DIR=/app/vectorstore \
    RERANK_CACHE=/app/models \
    RERANK_MODEL=ms-marco-MiniLM-L-12-v2

WORKDIR /app

# 1. Libraries first (cached layer: code changes rebuild in seconds)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 2. Download the reranker model at BUILD time, so containers start fast and work offline
RUN python -c "from flashrank import Ranker; Ranker(model_name='ms-marco-MiniLM-L-12-v2', cache_dir='/app/models')"

# 3. App code (PDFs are uploaded from the UI into /app/data)
COPY main.py .

# 4. Run as a normal user, not root
RUN useradd --create-home appuser \
    && mkdir -p /app/data /app/vectorstore \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# start-period gives the API time to load the saved index on restart
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
