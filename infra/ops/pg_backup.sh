#!/usr/bin/env bash
set -euo pipefail
# pg_dump/snapshot ตามกำหนด + ตรวจขนาด + อัปโหลดเข้ารหัส
echo "[iris-ops] running pg_backup.sh against target env=${IRIS_ENV:-staging}"
