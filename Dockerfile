FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PHARMASAFE_ENV=production PHARMASAFE_RAILWAY=true \
    HF_HUB_OFFLINE=1 HF_HUB_DISABLE_PROGRESS_BARS=1 TORCH_HOME=/app/torch \
    OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libglib2.0-0 ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 pharma
COPY backend/requirements-*.txt backend/runtime-versions.txt ./backend/
RUN python -m pip install --only-binary=:all: -r backend/requirements-railway.txt \
    && python -m pip check \
    && python -c "import boto3, cv2, psycopg, torch, torchvision; assert torch.version.cuda is None"
COPY backend/ ./backend/
COPY services/ ./services/
COPY ml/ ./ml/
COPY data/processed/ ./data/processed/
COPY artifacts/production_models.json ./artifacts/
RUN mkdir -p datasets torch artifacts/mode1_symptom_triage_v4 artifacts/mode2_convnext_tiny_v3 \
    artifacts/mode2_convnext_tiny_v4 artifacts/mode2_gate_v52 artifacts/mode3_efficientnet_v2_s \
    && chown pharma:pharma datasets torch artifacts/mode* \
    && test -f backend/triage/migrations/0001_initial.py
USER pharma
CMD ["python", "backend/railway_server.py", "serve"]
