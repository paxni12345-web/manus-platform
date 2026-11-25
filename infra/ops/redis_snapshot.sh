#!/usr/bin/env bash
set -euo pipefail
# snapshot Redis
echo "[iris-ops] running redis_snapshot.sh against target env=${IRIS_ENV:-staging}"
