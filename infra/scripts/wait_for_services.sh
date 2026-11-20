#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Manus Platform — Wait for Core Backing Services (Postgres, Redis, MinIO/S3)
# ==============================================================================
# Usage:
#   ./infra/scripts/wait_for_services.sh
#   ./infra/scripts/wait_for_services.sh -- <command> [args...]

WAIT_TIMEOUT_SECONDS="${WAIT_TIMEOUT_SECONDS:-60}"
WAIT_INTERVAL_SECONDS="${WAIT_INTERVAL_SECONDS:-2}"
WAIT_FOR_POSTGRES="${WAIT_FOR_POSTGRES:-true}"
WAIT_FOR_REDIS="${WAIT_FOR_REDIS:-true}"
WAIT_FOR_S3="${WAIT_FOR_S3:-true}"
WAIT_FOR_SEARXNG="${WAIT_FOR_SEARXNG:-false}"

if [ "${1:-}" = "--" ]; then
  shift
fi

find_python() {
  if [ -x ".venv/bin/python" ]; then
    echo ".venv/bin/python"
  elif command -v python3 >/dev/null 2>&1; then
    command -v python3
  elif command -v python >/dev/null 2>&1; then
    command -v python
  else
    echo ""
  fi
}

PYTHON_BIN="$(find_python)"

parse_url_host_port() {
  local url="$1"
  local default_port="$2"
  if [ -n "${PYTHON_BIN}" ]; then
    "${PYTHON_BIN}" - "$url" "$default_port" <<'PY'
import sys
from urllib.parse import urlsplit

raw_url, default_port = sys.argv[1], sys.argv[2]
parsed = urlsplit(raw_url)
host = parsed.hostname or ""
port = parsed.port or (443 if parsed.scheme == "https" else int(default_port))
print(f"{host} {port}")
PY
  else
    local stripped="${url#*://}"
    stripped="${stripped##*@}"
    stripped="${stripped%%/*}"
    local host="${stripped%%:*}"
    local port="${stripped#*:}"
    if [ "${port}" = "${stripped}" ] || [ -z "${port}" ]; then
      port="${default_port}"
    fi
    echo "${host} ${port}"
  fi
}

check_tcp() {
  local host="$1"
  local port="$2"
  if [ -n "${PYTHON_BIN}" ]; then
    "${PYTHON_BIN}" - "$host" "$port" <<'PY'
import socket
import sys

host, port = sys.argv[1], int(sys.argv[2])
with socket.create_connection((host, port), timeout=2):
    pass
PY
  elif command -v nc >/dev/null 2>&1; then
    nc -z -w 2 "${host}" "${port}" >/dev/null 2>&1
  else
    timeout 2 bash -c "exec 3<>/dev/tcp/${host}/${port}" >/dev/null 2>&1
  fi
}

wait_for_tcp() {
  local name="$1"
  local host="$2"
  local port="$3"
  local elapsed=0

  echo "[wait] Waiting for ${name} at ${host}:${port}..."
  until check_tcp "${host}" "${port}" >/dev/null 2>&1; do
    if [ "${elapsed}" -ge "${WAIT_TIMEOUT_SECONDS}" ]; then
      echo "[wait] ERROR: Timed out waiting for ${name} at ${host}:${port}." >&2
      return 1
    fi
    sleep "${WAIT_INTERVAL_SECONDS}"
    elapsed=$((elapsed + WAIT_INTERVAL_SECONDS))
  done
  echo "[wait] ${name} is reachable at ${host}:${port}."
}

if [ "${WAIT_FOR_POSTGRES}" = "true" ]; then
  PG_HOST="${POSTGRES_HOST:-postgres}"
  PG_PORT="${POSTGRES_PORT:-5432}"
  if [ -n "${DATABASE_URL:-}" ]; then
    read -r parsed_host parsed_port < <(parse_url_host_port "${DATABASE_URL}" "5432")
    if [ -n "${parsed_host}" ]; then
      PG_HOST="${parsed_host}"
      PG_PORT="${parsed_port}"
    fi
  fi
  wait_for_tcp "postgres" "${PG_HOST}" "${PG_PORT}"
fi

if [ "${WAIT_FOR_REDIS}" = "true" ]; then
  RD_HOST="${REDIS_HOST:-redis}"
  RD_PORT="${REDIS_PORT:-6379}"
  if [ -n "${REDIS_URL:-}" ]; then
    read -r parsed_host parsed_port < <(parse_url_host_port "${REDIS_URL}" "6379")
    if [ -n "${parsed_host}" ]; then
      RD_HOST="${parsed_host}"
      RD_PORT="${parsed_port}"
    fi
  fi
  wait_for_tcp "redis" "${RD_HOST}" "${RD_PORT}"
fi

S3_URL="${S3_ENDPOINT_URL:-${MINIO_ENDPOINT:-}}"
if [ "${WAIT_FOR_S3}" = "true" ] && [ -n "${S3_URL}" ]; then
  read -r s3_host s3_port < <(parse_url_host_port "${S3_URL}" "9000")
  if [ -n "${s3_host}" ]; then
    wait_for_tcp "s3/minio" "${s3_host}" "${s3_port}"
  fi
fi

if [ "${WAIT_FOR_SEARXNG}" = "true" ] && [ -n "${SEARXNG_URL:-}" ]; then
  read -r sx_host sx_port < <(parse_url_host_port "${SEARXNG_URL}" "8080")
  if [ -n "${sx_host}" ]; then
    wait_for_tcp "searxng" "${sx_host}" "${sx_port}"
  fi
fi

if [ "$#" -gt 0 ]; then
  exec "$@"
fi
