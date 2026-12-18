# ==============================================================================
# Dekhbal.ai — Multi-Stage Production Dockerfile
# Plan Part 12 & 14 (Phase 12): Cloud & Docker Packaging
# ==============================================================================

# ------------------------------------------------------------------------------
# Stage 1: Build React 18 + Vite + Tailwind Frontend
# ------------------------------------------------------------------------------
FROM node:20-alpine AS frontend-builder

WORKDIR /app/frontend

# Install dependencies cleanly inside Linux container (avoids cross-OS lockfile mismatches)
COPY frontend/package.json ./
RUN npm install --no-audit --no-fund --legacy-peer-deps

# Copy frontend source and build production bundle
COPY frontend/ ./
RUN rm -f package-lock.json && npm run build

# ------------------------------------------------------------------------------
# Stage 2: Production Python 3.11 Runtime (CV Pipeline + FastAPI + Static Server)
# ------------------------------------------------------------------------------
FROM python:3.11-slim AS runtime

# System dependencies for OpenCV, MediaPipe, FFmpeg, and healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    libegl1 \
    ffmpeg \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install lightweight CPU-only PyTorch first (~3GB smaller than CUDA wheel), then project dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu torch torchvision \
    && pip install --no-cache-dir -r requirements.txt

# Create runtime directories
RUN mkdir -p /app/output/clips /app/output/snapshots /app/output/uploads /app/output/benchmarks /app/models /app/data

# Copy any local AI models and ensure weights exist even on clean CI/Cloud builds
COPY models/ /app/models/
RUN python -c "from pathlib import Path; import urllib.request, shutil; \
    from ultralytics.utils.downloads import attempt_download_asset; \
    m = Path('/app/models'); m.mkdir(parents=True, exist_ok=True); \
    mp_url = 'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task'; \
    mp_f = m / 'pose_landmarker_full.task'; \
    mp_f.exists() or urllib.request.urlretrieve(mp_url, str(mp_f)); \
    yolo_f = (m / 'yolov8n.pt').resolve(); \
    y_src = None if yolo_f.exists() else Path(attempt_download_asset('yolov8n.pt')).resolve(); \
    (yolo_f.exists() or y_src == yolo_f or shutil.copy2(y_src, yolo_f)); \
    print('Models ready:', sorted(p.name for p in m.iterdir()))"

# Copy demo & benchmark videos
COPY output/sample_test.mp4 /app/output/sample_test.mp4
COPY output/benchmarks/ /app/output/benchmarks/

# Copy backend application source code, entrypoint files & documentation
COPY campusshield/ /app/campusshield/
COPY scripts/ /app/scripts/
COPY README.md app.py main.py /app/

# Copy built React frontend bundle from Stage 1
COPY --from=frontend-builder /app/frontend/dist /app/frontend/dist

# Copy startup entrypoint script & make runtime directories writable for non-root UID 1000 (Hugging Face Spaces / Cloud)
COPY docker/entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh \
    && chmod -R a+rwx /app/output /app/data /app/models

# Environment settings (Cloud PaaS $PORT respected automatically in entrypoint.sh)
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOME=/tmp \
    YOLO_CONFIG_DIR=/tmp/Ultralytics \
    MPLCONFIGDIR=/tmp/matplotlib \
    API_HOST=0.0.0.0 \
    API_PORT=8000 \
    DB_URL="sqlite+aiosqlite:////app/data/campusshield.db" \
    DETECTION_MODEL="/app/models/yolov8n.pt" \
    API_DEFAULT_SOURCE="/app/output/sample_test.mp4"

# Expose API and React Dashboard port
EXPOSE 8000

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=25s --retries=3 \
    CMD sh -c 'curl -f http://localhost:${PORT:-${API_PORT:-8000}}/health || exit 1'

ENTRYPOINT ["/bin/bash", "/app/entrypoint.sh"]
