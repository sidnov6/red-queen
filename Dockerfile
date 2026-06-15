# ---------------------------------------------------------------------------
# RED QUEEN — single-image deploy (Hugging Face Docker Space).
# Stage 1 builds the Next.js frontend as a static export; stage 2 is a CPU-only
# Python runtime where FastAPI serves BOTH the /api + WebSocket and the static
# frontend on one port (7860).
# ---------------------------------------------------------------------------

# ---- stage 1: build the dashboard ----
FROM node:20-bookworm-slim AS frontend
WORKDIR /fe
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
ENV NEXT_OUTPUT=export
ENV NEXT_PUBLIC_API_BASE=same-origin
RUN npm run build      # → /fe/out (static export)

# ---- stage 2: python runtime ----
FROM python:3.11-slim-bookworm AS runtime
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=7860 \
    FRONTEND_DIST=/app/frontend_dist \
    HF_HOME=/app/.cache/huggingface \
    TRANSFORMERS_CACHE=/app/.cache/huggingface

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential git curl && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# CPU-only torch first (much smaller than the default CUDA wheel), then the rest
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu "torch>=2.4"
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# backend source + the built frontend
COPY backend/ /app/backend/
COPY --from=frontend /fe/out /app/frontend_dist

# HF Spaces run as a non-root user (uid 1000); make writable dirs
RUN useradd -m -u 1000 user && \
    mkdir -p /app/artifacts /app/data /app/.cache && \
    chown -R user:user /app
USER user

EXPOSE 7860
WORKDIR /app/backend
CMD ["python", "-m", "uvicorn", "api.server:app", "--host", "0.0.0.0", "--port", "7860"]
