"""Signed zip user data export builder for PDPA/GDPR portability requests.

Callers: PdpaService and retention_worker.
Constraints: Includes only target user's records; generates expiring signed URL.
"""

from __future__ import annotations

import hashlib
import hmac
import io
import json
import zipfile
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from packages.contracts.common import utc_now


@dataclass(frozen=True, slots=True)
class ExportArchive:
    """Generated user export zip archive with expiring signed download URL."""

    user_id: str
    archive_bytes: bytes
    signed_url: str
    expires_at: datetime


def _sign_download_url(
    *,
    base_url: str,
    user_id: str,
    artifact_key: str,
    secret: str,
    expires_at: datetime,
) -> str:
    exp = int(expires_at.timestamp())
    msg = f"{user_id}:{artifact_key}:{exp}".encode()
    sig = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return f"{base_url.rstrip('/')}/{artifact_key}?exp={exp}&sig={sig}"


def verify_export_signature(
    *,
    user_id: str,
    artifact_key: str,
    exp: int,
    sig: str,
    secret: str,
    now: datetime | None = None,
) -> bool:
    """Verify signed export URL signature and expiration."""
    current = now or utc_now()
    if exp <= int(current.timestamp()):
        return False
    msg = f"{user_id}:{artifact_key}:{exp}".encode()
    expected = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected)


def build_user_export(
    *,
    user_id: str,
    records_by_category: dict[str, list[dict[str, Any]]],
    signing_secret: str,
    base_url: str = "https://exports.manus.local",
    ttl_seconds: int = 3600,
    now: datetime | None = None,
) -> ExportArchive:
    """Package user-scoped records into an in-memory zip and sign download URL."""
    current = now or utc_now()
    expires_at = current + timedelta(seconds=ttl_seconds)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for category, rows in sorted(records_by_category.items()):
            filtered = [
                r
                for r in rows
                if r.get("user_id") in (None, user_id)
                and r.get("owner_id") in (None, user_id)
            ]
            zf.writestr(
                f"{category}.json",
                json.dumps(filtered, indent=2, default=str),
            )
        zf.writestr(
            "README.md",
            (
                "# Personal Data Export\n\n"
                f"User ID: {user_id}\nGenerated: {current.isoformat()}\n"
            ),
        )
    artifact_key = f"exports/{user_id}/{int(current.timestamp())}.zip"
    signed_url = _sign_download_url(
        base_url=base_url,
        user_id=user_id,
        artifact_key=artifact_key,
        secret=signing_secret,
        expires_at=expires_at,
    )
    return ExportArchive(
        user_id=user_id,
        archive_bytes=buf.getvalue(),
        signed_url=signed_url,
        expires_at=expires_at,
    )


__all__ = ["ExportArchive", "build_user_export", "verify_export_signature"]
