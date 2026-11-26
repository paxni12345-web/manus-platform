"""Ban list management (account, email domain, IP) with TTL, unban, and audit log.

Callers: Trust & safety enforcement and abuse triage handlers.
Constraints: Every ban and unban records an immutable audit event with reason.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode


class BanTargetKind(StrEnum):
    """Supported entity types for ban list entries."""

    account = "account"
    email_domain = "email_domain"
    ip = "ip"


@dataclass(frozen=True, slots=True)
class BanEntry:
    """Active or expired ban list entry."""

    ban_id: str
    kind: BanTargetKind
    value: str
    reason: str
    created_by: str
    created_at: datetime
    expires_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class BanAuditRecord:
    """Immutable audit trail for ban and unban operations."""

    audit_id: str
    action: str
    kind: BanTargetKind
    value: str
    actor_id: str
    reason: str
    occurred_at: datetime


class BanListService:
    """Manages account/domain/IP bans with expiration, unban, and audit logging."""

    def __init__(self) -> None:
        self._bans: dict[tuple[BanTargetKind, str], BanEntry] = {}
        self._audit: list[BanAuditRecord] = []

    @property
    def audit_log(self) -> tuple[BanAuditRecord, ...]:
        """Return immutable snapshot of ban/unban audit events."""
        return tuple(self._audit)

    def ban(
        self,
        kind: BanTargetKind,
        value: str,
        *,
        reason: str,
        actor_id: str,
        ttl_hours: int | None = None,
        now: datetime | None = None,
    ) -> BanEntry:
        """Add or update a ban entry with optional TTL and audit record."""
        cleaned = value.strip().lower()
        if not cleaned or not reason.strip():
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Ban target value and reason are required"
            )
        ts = now or utc_now()
        expires_at = ts + timedelta(hours=ttl_hours) if ttl_hours is not None else None
        entry = BanEntry(
            ban_id=f"ban_{new_ulid()}",
            kind=kind,
            value=cleaned,
            reason=reason.strip(),
            created_by=actor_id,
            created_at=ts,
            expires_at=expires_at,
        )
        self._bans[(kind, cleaned)] = entry
        self._audit.append(
            BanAuditRecord(
                audit_id=new_ulid(),
                action="ban",
                kind=kind,
                value=cleaned,
                actor_id=actor_id,
                reason=reason.strip(),
                occurred_at=ts,
            )
        )
        return entry

    def is_banned(
        self, kind: BanTargetKind, value: str, *, now: datetime | None = None
    ) -> bool:
        """Return True if target has an active non-expired ban."""
        entry = self._bans.get((kind, value.strip().lower()))
        if entry is None:
            return False
        ts = now or utc_now()
        if entry.expires_at is not None and entry.expires_at <= ts:
            return False
        return True

    def unban(
        self,
        kind: BanTargetKind,
        value: str,
        *,
        reason: str,
        actor_id: str,
        now: datetime | None = None,
    ) -> None:
        """Remove a ban entry and record an unban audit event."""
        cleaned = value.strip().lower()
        if not reason.strip():
            raise AppError(ErrorCode.VALIDATION_ERROR, "Unban reason is required")
        if (kind, cleaned) not in self._bans:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Ban entry not found")
        del self._bans[(kind, cleaned)]
        self._audit.append(
            BanAuditRecord(
                audit_id=new_ulid(),
                action="unban",
                kind=kind,
                value=cleaned,
                actor_id=actor_id,
                reason=reason.strip(),
                occurred_at=now or utc_now(),
            )
        )


__all__ = ["BanAuditRecord", "BanEntry", "BanListService", "BanTargetKind"]
