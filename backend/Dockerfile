# SakhiSahay API for a single-instance host (Cloud Run, Hugging Face Spaces, any Docker VM).
# The embedding model and the knowledge index are built into the image, so start-up needs no network.
# Records and sessions live in SQLite inside the container: they reset when the instance is replaced.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/hf \
    EMBEDDING_MODEL=intfloat/multilingual-e5-small

WORKDIR /app
COPY requirements.txt .
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install -r requirements.txt

# Download the multilingual embedding model once, at build time.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('intfloat/multilingual-e5-small')"

COPY app ./app
COPY data/knowledge ./data/knowledge
COPY data/medicines ./data/medicines

# Build the vector index from the committed text snapshots (no network) into the image.
RUN HF_HUB_OFFLINE=1 APP_ENV=development AUTH_MODE=local LLM_PROVIDER=none python -m app.knowledge.ingest --offline

ENV HF_HUB_OFFLINE=1 \
    APP_ENV=production \
    AUTH_MODE=session \
    LLM_PROVIDER=groq \
    LOG_LEVEL=INFO

# Set at deploy time: AUTH_ORIGIN (the Vercel address), GROQ_API_KEY and SAKHISAHAY_ACCESS_KEY (secrets).
# One worker only: the embedded vector store and SQLite are single-process.
CMD ["sh", "-c", "python -m app.accounts --ensure-from-env && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
