#!/usr/bin/env bash
set -euo pipefail
# ซ้อมกู้ระบบรายเดือนแล้ววัด RTO/RPO พิมพ์รายงาน
echo "[iris-ops] running restore_drill.sh against target env=${IRIS_ENV:-staging}"
