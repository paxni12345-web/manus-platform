"""Authenticated temporary web preview server backed by PreviewSpec."""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.sandbox_ext2 import PreviewSpec


class PreviewAccessError(PermissionError):
    """Raised when a preview request is unauthorized or expired."""


class PreviewServer:
    """Manage authenticated, expiring preview URLs for sandbox web outputs."""

    def __init__(self, base_origin: str = "https://preview.local") -> None:
        self._base_origin = base_origin.rstrip("/")
        self._previews: dict[str, PreviewSpec] = {}
        self._closed: set[str] = set()

    def create_preview(
        self,
        *,
        task_id: str,
        owner_id: str,
        port: int,
        ttl_seconds: int = 900,
        now: datetime | None = None,
    ) -> tuple[PreviewSpec, str]:
        """Register a preview server and return (PreviewSpec, raw_access_token)."""
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        current = _utc(now)
        raw_token = secrets.token_urlsafe(24)
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        preview_id = new_ulid()
        spec = PreviewSpec(
            preview_id=preview_id,
            task_id=task_id,
            owner_id=owner_id,
            port=port,
            target_url=f"http://127.0.0.1:{port}",
            token_hash=token_hash,
            expires_at=current + timedelta(seconds=ttl_seconds),
        )
        self._previews[preview_id] = spec
        return spec, raw_token

    def preview_url(self, preview_id: str) -> str:
        """Return external URL for a registered preview."""
        if preview_id not in self._previews:
            raise KeyError(f"Unknown preview_id: {preview_id}")
        return f"{self._base_origin}/{preview_id}"

    def authorize(
        self,
        preview_id: str,
        *,
        requester_id: str,
        raw_token: str,
        now: datetime | None = None,
    ) -> PreviewSpec:
        """Verify ownership, token hash, and expiry; close expired previews."""
        spec = self._previews.get(preview_id)
        if spec is None or preview_id in self._closed:
            raise PreviewAccessError("Preview is closed or does not exist")

        current = _utc(now)
        if current >= _utc(spec.expires_at):
            self.close_preview(preview_id)
            raise PreviewAccessError("Preview has expired and is now closed")

        if requester_id != spec.owner_id:
            raise PreviewAccessError("Unauthorized user for preview")

        candidate_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        if not secrets.compare_digest(candidate_hash, spec.token_hash):
            raise PreviewAccessError("Invalid preview token")

        return spec

    def close_preview(self, preview_id: str) -> bool:
        """Close an active preview."""
        if preview_id in self._previews and preview_id not in self._closed:
            self._closed.add(preview_id)
            return True
        return False

    def is_open(self, preview_id: str, *, now: datetime | None = None) -> bool:
        """Return True if preview exists, is not closed, and is not expired."""
        spec = self._previews.get(preview_id)
        if spec is None or preview_id in self._closed:
            return False
        if _utc(now) >= _utc(spec.expires_at):
            self._closed.add(preview_id)
            return False
        return True


def _utc(value: datetime | None) -> datetime:
    dt = value or utc_now()
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt
