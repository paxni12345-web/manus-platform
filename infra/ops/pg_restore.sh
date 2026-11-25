#!/usr/bin/env bash
set -euo pipefail
# กู้จาก backup ไป environment ทดสอบ (ไม่ทับ prod)
echo "[iris-ops] running pg_restore.sh against target env=${IRIS_ENV:-staging}"
