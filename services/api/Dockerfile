# syntax=docker/dockerfile:1.7
# NeuroScan AI inference API — Google Cloud Run (CPU, ONNX Runtime; no torch).
# Build from the repository root so the shared `ml/alzmri` package is in context:
#   docker build -f services/api/Dockerfile \
#     --build-arg HF_REPO=<user>/neuroscan-models --build-arg MODEL_VERSION=1.0.0 \
#     --build-arg HF_REVISION=<commit sha> --secret id=hf_token,env=HF_TOKEN -t neuroscan-api .
# Without HF_REPO the image uses whatever bundle is in services/api/models (e.g. smoke models).
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    FASTEMBED_CACHE_PATH=/opt/fastembed HF_HUB_DISABLE_TELEMETRY=1
WORKDIR /app

COPY services/api/requirements.txt .
RUN pip install -r requirements.txt

COPY ml/pyproject.toml ml/README.md /tmp/ml/
COPY ml/alzmri /tmp/ml/alzmri
RUN pip install /tmp/ml && rm -rf /tmp/ml

# Bake the embedding model into the image (no download on cold start).
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5')"

# Model bundle: pinned revision from the private HF repo, verified against head.json sha256.
ARG HF_REPO=""
ARG HF_REVISION="main"
ARG MODEL_VERSION=""
COPY services/api/models /app/models
COPY services/api/scripts/fetch_models.py /tmp/fetch_models.py
RUN --mount=type=secret,id=hf_token,required=false \
    if [ -n "$HF_REPO" ]; then \
      HF_TOKEN="$(cat /run/secrets/hf_token 2>/dev/null || true)" \
      python /tmp/fetch_models.py --repo "$HF_REPO" --version "$MODEL_VERSION" \
        --revision "$HF_REVISION" --dest /app/models; \
    fi && test -f /app/models/ensemble.json

COPY services/api/app /app/app
RUN useradd --create-home --uid 10001 app && chown -R app /app /opt/fastembed
USER app
ENV PORT=8080 MODEL_DIR=/app/models
EXPOSE 8080
CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1 --proxy-headers --forwarded-allow-ips='*'
