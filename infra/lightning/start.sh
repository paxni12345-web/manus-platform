#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Manus Platform — Lightning AI Studio Supervisor & Startup Script (ADR-007)
# ==============================================================================
# Runs API (:8000), Worker, Next.js Web (:3000), and optional internal SearXNG
# (:8099 with infra/searxng/settings.yml) on a single Lightning AI Studio.
# Usage:
#   ./infra/lightning/start.sh          # Start services & supervise in loop
#   ./infra/lightning/start.sh --once   # Single start/health pass and exit

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
LOG_DIR="${LOG_DIR:-${HOME}/logs/manus}"
PID_DIR="${PID_DIR:-/tmp/manus-lightning-pids}"
SUPERVISOR_INTERVAL="${SUPERVISOR_INTERVAL:-30}"
ENABLE_SEARXNG="${ENABLE_SEARXNG:-true}"
SEARXNG_DIR="${SEARXNG_DIR:-${HOME}/searxng}"
SEARXNG_PORT="${SEARXNG_PORT:-8099}"
API_PORT="${API_PORT:-8000}"
WEB_PORT="${WEB_PORT:-3000}"
ONCE=0
[ "${1:-}" = "--once" ] && ONCE=1

mkdir -p "${LOG_DIR}" "${PID_DIR}"
cd "${REPO_ROOT}"

log() { printf '%s [lightning] %s\n' "$(date '+%F %T')" "$*" | tee -a "${LOG_DIR}/supervisor.log"; }

PYTHON_BIN="python3"
[ -x "${REPO_ROOT}/.venv/bin/python" ] && PYTHON_BIN="${REPO_ROOT}/.venv/bin/python"

# Validate Non-Docker Sandbox Fallback Mode (ADR-005, ADR-007)
validate_sandbox_mode() {
  export SANDBOX_PROVIDER="${SANDBOX_PROVIDER:-docker}"
  if [ "${SANDBOX_PROVIDER}" = "docker" ] && [ -z "${DOCKER_HOST:-}" ]; then
    if ! command -v docker >/dev/null 2>&1 || ! docker info >/dev/null 2>&1; then
      if [ "${ALLOW_LOCAL_SUBPROCESS_FALLBACK:-false}" = "true" ]; then
        if [ "${APP_ENV:-development}" = "production" ]; then
          log "ERROR: Local subprocess fallback is forbidden when APP_ENV=production; configure E2B, Fly, or remote DOCKER_HOST."
          exit 1
        fi
        export DEV_SINGLE_USER_BYPASS="${DEV_SINGLE_USER_BYPASS:-true}"
        log "WARN: No local Docker daemon on Studio; using single-user dev subprocess fallback."
      else
        log "ERROR: Studio lacks Docker daemon. Set SANDBOX_PROVIDER=e2b|fly, set remote DOCKER_HOST, or ALLOW_LOCAL_SUBPROCESS_FALLBACK=true (single-user dev only)."
        exit 1
      fi
    fi
  fi
}

is_running() {
  local pid_file="${PID_DIR}/$1.pid"
  [ -f "${pid_file}" ] && kill -0 "$(cat "${pid_file}")" 2>/dev/null
}

start_searxng() {
  [ "${ENABLE_SEARXNG}" = "true" ] || return 0
  if curl -fsS --max-time 3 "http://127.0.0.1:${SEARXNG_PORT}/search?q=ping&format=json" >/dev/null 2>&1; then
    export SEARXNG_URL="http://127.0.0.1:${SEARXNG_PORT}"
    return 0
  fi
  if [ ! -f "${SEARXNG_DIR}/searx/webapp.py" ]; then
    log "WARN: SearXNG checkout not found at ${SEARXNG_DIR}; relying on SEARXNG_URL or fallback search providers."
    return 0
  fi
  local secret="${SEARXNG_SECRET:-${SEARXNG_SECRET_KEY:-}}"
  if [ -z "${secret}" ]; then
    secret="$("${PYTHON_BIN}" -c 'import secrets; print(secrets.token_hex(32))')"
  fi
  log "Starting internal SearXNG on 127.0.0.1:${SEARXNG_PORT}..."
  (
    cd "${SEARXNG_DIR}"
    export PYTHONPATH="${SEARXNG_DIR}"
    export SEARXNG_SETTINGS_PATH="${REPO_ROOT}/infra/searxng/settings.yml"
    export SEARXNG_BIND_ADDRESS="127.0.0.1"
    export SEARXNG_PORT="${SEARXNG_PORT}"
    export SEARXNG_SECRET="${secret}"
    nohup "${PYTHON_BIN}" searx/webapp.py >> "${LOG_DIR}/searxng.log" 2>&1 &
    echo $! > "${PID_DIR}/searxng.pid"
  )
  export SEARXNG_URL="http://127.0.0.1:${SEARXNG_PORT}"
}

start_api() {
  if curl -fsS --max-time 3 "http://127.0.0.1:${API_PORT}/healthz" >/dev/null 2>&1; then
    return 0
  fi
  log "Starting API on 0.0.0.0:${API_PORT}..."
  nohup "${REPO_ROOT}/infra/scripts/migrate_and_start.sh" \
    "${PYTHON_BIN}" -m uvicorn apps.api.main:create_app --factory \
    --host 0.0.0.0 --port "${API_PORT}" >> "${LOG_DIR}/api.log" 2>&1 &
  echo $! > "${PID_DIR}/api.pid"
}

start_worker() {
  is_running "worker" && return 0
  log "Starting Worker..."
  nohup env RUN_MIGRATIONS=false "${REPO_ROOT}/infra/scripts/wait_for_services.sh" -- \
    "${PYTHON_BIN}" -m apps.worker.main >> "${LOG_DIR}/worker.log" 2>&1 &
  echo $! > "${PID_DIR}/worker.pid"
}

start_web() {
  if curl -fsS --max-time 3 "http://127.0.0.1:${WEB_PORT}" >/dev/null 2>&1; then
    return 0
  fi
  log "Starting Web UI on 0.0.0.0:${WEB_PORT}..."
  if [ -f "${REPO_ROOT}/apps/web/.next/standalone/apps/web/server.js" ]; then
    nohup env PORT="${WEB_PORT}" HOSTNAME="0.0.0.0" \
      node "${REPO_ROOT}/apps/web/.next/standalone/apps/web/server.js" >> "${LOG_DIR}/web.log" 2>&1 &
  else
    nohup pnpm --filter @agent/web exec next start -H 0.0.0.0 -p "${WEB_PORT}" \
      >> "${LOG_DIR}/web.log" 2>&1 &
  fi
  echo $! > "${PID_DIR}/web.pid"
}

cleanup() {
  log "Stopping managed Lightning Studio processes..."
  for svc in web worker api searxng; do
    if is_running "${svc}"; then
      kill "$(cat "${PID_DIR}/${svc}.pid")" 2>/dev/null || true
    fi
  done
}
trap cleanup INT TERM

validate_sandbox_mode
check_and_start_all() {
  start_searxng
  start_api
  start_worker
  start_web
}

check_and_start_all
if [ "${ONCE}" -eq 1 ]; then
  log "Single startup pass complete (--once)."
  exit 0
fi

log "Supervisor active (interval=${SUPERVISOR_INTERVAL}s, logs=${LOG_DIR})."
while true; do
  sleep "${SUPERVISOR_INTERVAL}"
  check_and_start_all
done
