#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Manus Platform — Wait, Run Alembic Migrations, and Start Service
# ==============================================================================
# Usage:
#   ./infra/scripts/migrate_and_start.sh uvicorn apps.api.main:create_app --factory --host 0.0.0.0 --port 8000
#   SERVICE_ROLE=worker RUN_MIGRATIONS=false ./infra/scripts/migrate_and_start.sh

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

SKIP_WAIT_FOR_SERVICES="${SKIP_WAIT_FOR_SERVICES:-false}"
RUN_MIGRATIONS="${RUN_MIGRATIONS:-true}"
ALEMBIC_CONFIG="${ALEMBIC_CONFIG:-${REPO_ROOT}/packages/db/migrations/alembic.ini}"
SERVICE_ROLE="${SERVICE_ROLE:-api}"

resolve_python() {
  if [ -x "${REPO_ROOT}/.venv/bin/python" ]; then
    echo "${REPO_ROOT}/.venv/bin/python"
  elif command -v python3 >/dev/null 2>&1; then
    command -v python3
  else
    command -v python
  fi
}

PYTHON_BIN="$(resolve_python)"

if [ "${SKIP_WAIT_FOR_SERVICES}" != "true" ]; then
  "${SCRIPT_DIR}/wait_for_services.sh"
fi

if [ "${RUN_MIGRATIONS}" = "true" ]; then
  echo "[start] Running Alembic migrations (${ALEMBIC_CONFIG})..."
  if [ -x "${REPO_ROOT}/.venv/bin/alembic" ]; then
    "${REPO_ROOT}/.venv/bin/alembic" -c "${ALEMBIC_CONFIG}" upgrade head
  elif command -v alembic >/dev/null 2>&1; then
    alembic -c "${ALEMBIC_CONFIG}" upgrade head
  else
    "${PYTHON_BIN}" -m alembic -c "${ALEMBIC_CONFIG}" upgrade head
  fi
fi

if [ "$#" -gt 0 ]; then
  exec "$@"
fi

case "${SERVICE_ROLE}" in
  api)
    if [ -x "${REPO_ROOT}/.venv/bin/uvicorn" ]; then
      UVICORN_BIN="${REPO_ROOT}/.venv/bin/uvicorn"
    elif command -v uvicorn >/dev/null 2>&1; then
      UVICORN_BIN="$(command -v uvicorn)"
    else
      exec "${PYTHON_BIN}" -m uvicorn apps.api.main:create_app \
        --factory \
        --host "${API_HOST:-0.0.0.0}" \
        --port "${API_PORT:-8000}"
    fi
    exec "${UVICORN_BIN}" apps.api.main:create_app \
      --factory \
      --host "${API_HOST:-0.0.0.0}" \
      --port "${API_PORT:-8000}"
    ;;
  worker)
    exec "${PYTHON_BIN}" -m apps.worker.main
    ;;
  *)
    echo "[start] ERROR: Unsupported SERVICE_ROLE='${SERVICE_ROLE}' (expected 'api' or 'worker')." >&2
    exit 1
    ;;
esac
