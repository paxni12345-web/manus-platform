"""Read-only task sharing to org members and revocable external share links.

Callers: apps/api/routers/share.py, apps/api/routers/workspaces.py, and unit tests.
Constraints: Revoked or expired share links are rejected immediately; <= 280 LOC.
"""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Permission
from packages.orgs.rbac import require_permission


def _hash_share_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class ShareLink:
    """Read-only task share record."""

    id: str
    org_id: str
    task_id: str
    created_by: str
    token_hash: str
    expires_at: datetime | None = None
    revoked_at: datetime | None = None


class ShareService:
    """Manages read-only task sharing links and org-member share grants."""

    def __init__(self) -> None:
        self._links: dict[str, ShareLink] = {}
        self._by_hash: dict[str, str] = {}

    def create_share_link(
        self,
        actor: Member,
        task_id: str,
        *,
        ttl_hours: int | None = 168,
        now: datetime | None = None,
    ) -> tuple[ShareLink, str]:
        """Create a read-only share link for task_id and return (link, raw_token)."""
        require_permission(actor, Permission.tasks_read)
        current = now or datetime.now(tz=UTC)
        raw_token = secrets.token_urlsafe(24)
        token_hash = _hash_share_token(raw_token)
        expires_at = (
            current + timedelta(hours=ttl_hours) if ttl_hours is not None else None
        )
        link = ShareLink(
            id=new_ulid(),
            org_id=actor.org_id,
            task_id=task_id,
            created_by=actor.user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self._links[link.id] = link
        self._by_hash[token_hash] = link.id
        return link, raw_token

    def resolve_share_token(
        self,
        raw_token: str,
        now: datetime | None = None,
    ) -> ShareLink:
        """Resolve an active, non-expired, non-revoked share token."""
        link_id = self._by_hash.get(_hash_share_token(raw_token))
        if link_id is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Shared task link not found")
        link = self._links[link_id]
        if link.revoked_at is not None:
            raise AppError(
                ErrorCode.NOT_FOUND_TASK, "Shared task link has been revoked"
            )
        current = now or datetime.now(tz=UTC)
        if link.expires_at is not None and current >= link.expires_at:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Shared task link has expired")
        return link

    def revoke_share_link(self, link_id: str, actor: Member) -> None:
        """Revoke an existing share link owned by actor's organization."""
        require_permission(actor, Permission.tasks_write)
        link = self._links.get(link_id)
        if link is None or link.org_id != actor.org_id:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Shared task link not found")
        link.revoked_at = datetime.now(tz=UTC)


__all__ = ["ShareLink", "ShareService"]
