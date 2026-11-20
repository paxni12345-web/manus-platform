#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Manus Platform — MinIO Bucket & Dev Policy Initialization
# ==============================================================================
# Creates the artifact bucket idempotently, disables anonymous public access,
# and optionally provisions a bucket-scoped non-root service user when
# S3_ACCESS_KEY_ID / S3_SECRET_ACCESS_KEY differ from MINIO_ROOT_*.
# NOTE: Written to stay compatible with POSIX sh fallback in minimal mc images.

MINIO_ENDPOINT="${MINIO_ENDPOINT:-${S3_ENDPOINT_URL:-http://minio:9000}}"
ROOT_USER="${MINIO_ROOT_USER:-${S3_ACCESS_KEY_ID:-}}"
ROOT_PASS="${MINIO_ROOT_PASSWORD:-${S3_SECRET_ACCESS_KEY:-}}"
BUCKET_NAME="${S3_BUCKET:-manus-artifacts}"
APP_ACCESS_KEY="${S3_ACCESS_KEY_ID:-}"
APP_SECRET_KEY="${S3_SECRET_ACCESS_KEY:-}"
WAIT_SECONDS="${MINIO_INIT_TIMEOUT:-60}"

if [ -z "${ROOT_USER}" ] || [ -z "${ROOT_PASS}" ]; then
  echo "[minio-init] ERROR: MINIO_ROOT_USER/MINIO_ROOT_PASSWORD (or S3_ACCESS_KEY_ID/S3_SECRET_ACCESS_KEY) must be set." >&2
  exit 1
fi

elapsed=0
until mc alias set local "${MINIO_ENDPOINT}" "${ROOT_USER}" "${ROOT_PASS}" >/dev/null 2>&1; do
  if [ "${elapsed}" -ge "${WAIT_SECONDS}" ]; then
    echo "[minio-init] ERROR: Timed out waiting for MinIO at ${MINIO_ENDPOINT}." >&2
    exit 1
  fi
  sleep 2
  elapsed=$((elapsed + 2))
done

echo "[minio-init] Ensuring bucket '${BUCKET_NAME}' exists..."
mc mb --ignore-existing "local/${BUCKET_NAME}"

# Enforce private bucket policy (downloads must use presigned URLs).
mc anonymous set none "local/${BUCKET_NAME}"

# Optional: provision scoped non-root app credentials for local dev/staging.
if [ -n "${APP_ACCESS_KEY}" ] && [ -n "${APP_SECRET_KEY}" ] && [ "${APP_ACCESS_KEY}" != "${ROOT_USER}" ]; then
  POLICY_NAME="manus-app-${BUCKET_NAME}"
  POLICY_FILE="/tmp/${POLICY_NAME}.json"
  cat > "${POLICY_FILE}" <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetBucketLocation",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::${BUCKET_NAME}"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:DeleteObject"
      ],
      "Resource": [
        "arn:aws:s3:::${BUCKET_NAME}/*"
      ]
    }
  ]
}
EOF
  mc admin policy create local "${POLICY_NAME}" "${POLICY_FILE}" >/dev/null 2>&1 || true
  mc admin user add local "${APP_ACCESS_KEY}" "${APP_SECRET_KEY}" >/dev/null 2>&1 || true
  mc admin policy attach local "${POLICY_NAME}" --user "${APP_ACCESS_KEY}" >/dev/null 2>&1 || true
  rm -f "${POLICY_FILE}"
  echo "[minio-init] Configured scoped policy '${POLICY_NAME}' for user '${APP_ACCESS_KEY}'."
fi

echo "[minio-init] MinIO initialization complete for bucket '${BUCKET_NAME}'."
