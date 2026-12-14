#!/usr/bin/env bash
# ==============================================================================
# Dekhbal.ai — Docker & Cloud Container Startup Entrypoint
# ==============================================================================

set -e

LISTEN_PORT="${PORT:-${API_PORT:-8000}}"
LISTEN_HOST="${API_HOST:-0.0.0.0}"

echo "=========================================================="
echo "  Dekhbal.ai — Security Command Center starting...        "
echo "=========================================================="

# Ensure required directories exist
mkdir -p /app/output/clips /app/output/snapshots /app/output/uploads /app/output/benchmarks /app/data /app/models

echo "[1/3] Storage & Output directories verified."

# Display environment info
echo "[2/3] Environment: Host=${LISTEN_HOST}, Port=${LISTEN_PORT}"
echo "      Database URL: ${DB_URL:-sqlite+aiosqlite:////app/data/campusshield.db}"

# Execute Uvicorn server (which in lifespan initializes DB and starts video pipeline)
echo "[3/3] Starting FastAPI + AI Background Worker..."
exec uvicorn campusshield.api.app:app \
    --host "${LISTEN_HOST}" \
    --port "${LISTEN_PORT}" \
    --proxy-headers \
    --forwarded-allow-ips="*"
