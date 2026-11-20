#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Manus Platform — Container Healthcheck Script
# ==============================================================================
# Probes /healthz (or HEALTHCHECK_URL / $1) and exits 0 only on 2xx/3xx status.

TARGET_URL="${1:-${HEALTHCHECK_URL:-http://127.0.0.1:${API_PORT:-8000}${HEALTHCHECK_PATH:-/healthz}}}"
TIMEOUT_SECONDS="${HEALTHCHECK_TIMEOUT:-5}"

if command -v curl >/dev/null 2>&1; then
  exec curl --fail --silent --show-error --max-time "${TIMEOUT_SECONDS}" "${TARGET_URL}" >/dev/null
fi

if command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
elif [ -x ".venv/bin/python" ]; then
  PYTHON_BIN=".venv/bin/python"
else
  echo "[healthcheck] ERROR: Neither curl nor python3 is available." >&2
  exit 1
fi

exec "${PYTHON_BIN}" - "${TARGET_URL}" "${TIMEOUT_SECONDS}" <<'PY'
import sys
import urllib.request

url, timeout_s = sys.argv[1], float(sys.argv[2])
with urllib.request.urlopen(url, timeout=timeout_s) as resp:
    if 200 <= resp.status < 400:
        sys.exit(0)
    sys.exit(1)
PY
