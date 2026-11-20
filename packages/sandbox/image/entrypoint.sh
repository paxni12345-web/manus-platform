#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Manus Platform — Hardened Sandbox Container Entrypoint
# ==============================================================================
# Prepares /workspace and /tmp under a read-only rootfs, drops privileges to
# non-root `sandbox` user if invoked as UID 0, and launches toolserver.

WORKSPACE_ROOT="${SANDBOX_WORKSPACE_ROOT:-/workspace}"
TOOLSERVER_HOST="${TOOLSERVER_HOST:-0.0.0.0}"
TOOLSERVER_PORT="${TOOLSERVER_PORT:-8081}"
SANDBOX_USER="${SANDBOX_USER:-sandbox}"

# Ensure temp/cache directories live under writable tmpfs (/tmp) or /workspace.
export HOME="${HOME:-/tmp/sandbox-home}"
export MPLBACKEND="${MPLBACKEND:-Agg}"
export MPLCONFIGDIR="${MPLCONFIGDIR:-/tmp/matplotlib}"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-/tmp/.cache}"
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-/opt/pw-browsers}"
export PYTHONPATH="${PYTHONPATH:-/opt/toolserver:/app}"

mkdir -p "${WORKSPACE_ROOT}" "${HOME}" "${MPLCONFIGDIR}" "${XDG_CACHE_HOME}"

if [ "$(id -u)" -eq 0 ]; then
  SANDBOX_UID="$(id -u "${SANDBOX_USER}")"
  SANDBOX_GID="$(id -g "${SANDBOX_USER}")"
  chown -R "${SANDBOX_UID}:${SANDBOX_GID}" "${WORKSPACE_ROOT}" "${HOME}" "${MPLCONFIGDIR}" "${XDG_CACHE_HOME}" 2>/dev/null || true
  exec setpriv --reuid="${SANDBOX_UID}" --regid="${SANDBOX_GID}" --clear-groups "$0" "$@"
fi

cd "${WORKSPACE_ROOT}"

if [ "$#" -gt 0 ]; then
  exec "$@"
fi

exec python3 -m uvicorn packages.sandbox.toolserver.app:app \
  --host "${TOOLSERVER_HOST}" \
  --port "${TOOLSERVER_PORT}" \
  --log-level "${TOOLSERVER_LOG_LEVEL:-info}"
