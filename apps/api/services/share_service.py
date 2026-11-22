"""Create, resolve, and revoke SHA-256 hashed public share replay links.

Callers: apps/api/routers/share.py and unit tests.
Constraints: Stores only token_hash (never plaintext token); enforces expiry & revoke.
"""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from packages.contracts.errors import AppError, ErrorCode


@dataclass
class ShareLinkRecord:
    """Stored share link metadata (token_hash only)."""

    share_id: str
    task_id: str
    owner_user_id: str
    token_hash: str
    expires_at: datetime | None = None
    revoked_at: datetime | None = None


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@dataclass
class ShareService:
    """Manages read-only public replay share links with hashed tokens and revocation."""

    _now: Callable[[], datetime] = field(default=lambda: datetime.now(UTC))
    _by_hash: dict[str, ShareLinkRecord] = field(default_factory=dict)

    def create_share(
        self,
        *,
        task_id: str,
        owner_user_id: str,
        ttl_hours: int | None = 168,
    ) -> tuple[str, ShareLinkRecord]:
        """Mint a new share token and store only its SHA-256 hash."""
        token = f"shr_{secrets.token_urlsafe(24)}"
        th = _hash_token(token)
        exp = (
            self._now() + timedelta(hours=ttl_hours) if ttl_hours is not None else None
        )
        rec = ShareLinkRecord(
            share_id=f"share_{len(self._by_hash) + 1}",
            task_id=task_id,
            owner_user_id=owner_user_id,
            token_hash=th,
            expires_at=exp,
        )
        self._by_hash[th] = rec
        return token, rec

    def resolve_share(self, token: str) -> ShareLinkRecord:
        """Resolve an active, non-expired, non-revoked share token."""
        rec = self._by_hash.get(_hash_token(token))
        if rec is None or rec.revoked_at is not None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Share link not found or revoked")
        if rec.expires_at is not None and self._now() >= rec.expires_at:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Share link expired")
        return rec

    def revoke_share(self, *, share_id: str, owner_user_id: str) -> bool:
        """Revoke a share link owned by `owner_user_id`."""
        for rec in self._by_hash.values():
            if rec.share_id == share_id and rec.owner_user_id == owner_user_id:
                rec.revoked_at = self._now()
                return True
        return False
