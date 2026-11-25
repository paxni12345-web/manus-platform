"""Time-bounded, audited emergency break-glass access with post-incident review."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict

from packages.contracts.enterprise import BreakGlassGrant


class BreakGlassError(PermissionError):
    """Raised when a break-glass grant is invalid, expired, or abused."""


class BreakGlassAuditEntry(BaseModel):
    """Immutable audit record emitted for every break-glass lifecycle event."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    grant_id: str
    org_id: str
    actor_id: str
    event: Literal["granted", "used", "expired", "revoked", "reviewed"]
    reason: str
    timestamp: datetime
    alert_sent: bool = True
    reviewer_id: str | None = None


class BreakGlassManager:
    """Manages time-bounded emergency access with mandatory audit and alerts."""

    def __init__(
        self,
        *,
        max_duration_minutes: int = 240,
        alert_hook: Callable[[BreakGlassAuditEntry], None] | None = None,
    ) -> None:
        self._max_duration_minutes = max_duration_minutes
        self._alert_hook = alert_hook
        self._grants: dict[str, BreakGlassGrant] = {}
        self._audit_log: list[BreakGlassAuditEntry] = []

    def grant_access(
        self,
        grant_id: str,
        org_id: str,
        actor_id: str,
        reason: str,
        *,
        duration_minutes: int = 30,
        now: datetime | None = None,
    ) -> BreakGlassGrant:
        """Issue a time-bounded break-glass grant and emit an immediate alert."""
        if duration_minutes < 1 or duration_minutes > self._max_duration_minutes:
            raise BreakGlassError(
                f"duration_minutes must be between 1 and {self._max_duration_minutes}"
            )
        ts = now or datetime.now(UTC)
        grant = BreakGlassGrant(
            grant_id=grant_id,
            org_id=org_id,
            actor_id=actor_id,
            reason=reason,
            expires_at=ts + timedelta(minutes=duration_minutes),
            active=True,
        )
        self._grants[grant_id] = grant
        self._emit_audit(
            BreakGlassAuditEntry(
                grant_id=grant_id,
                org_id=org_id,
                actor_id=actor_id,
                event="granted",
                reason=reason,
                timestamp=ts,
                alert_sent=True,
            ),
            notify=True,
        )
        return grant

    def check_active(
        self, grant_id: str, *, now: datetime | None = None
    ) -> BreakGlassGrant:
        """Verify that a break-glass grant is active and unexpired."""
        grant = self._grants.get(grant_id)
        if grant is None or not grant.active:
            raise BreakGlassError(f"Break-glass grant {grant_id!r} is not active")
        ts = now or datetime.now(UTC)
        if ts >= grant.expires_at:
            expired = grant.model_copy(update={"active": False})
            self._grants[grant_id] = expired
            self._emit_audit(
                BreakGlassAuditEntry(
                    grant_id=grant_id,
                    org_id=grant.org_id,
                    actor_id=grant.actor_id,
                    event="expired",
                    reason=grant.reason,
                    timestamp=ts,
                    alert_sent=False,
                )
            )
            raise BreakGlassError(f"Break-glass grant {grant_id!r} has expired")
        return grant

    def record_use(
        self,
        grant_id: str,
        action: str,
        *,
        now: datetime | None = None,
    ) -> BreakGlassAuditEntry:
        """Record an action taken under an active break-glass grant."""
        grant = self.check_active(grant_id, now=now)
        ts = now or datetime.now(UTC)
        entry = BreakGlassAuditEntry(
            grant_id=grant_id,
            org_id=grant.org_id,
            actor_id=grant.actor_id,
            event="used",
            reason=f"{grant.reason} | action={action}",
            timestamp=ts,
            alert_sent=True,
        )
        self._emit_audit(entry, notify=True)
        return entry

    def review_grant(
        self,
        grant_id: str,
        reviewer_id: str,
        *,
        now: datetime | None = None,
    ) -> BreakGlassAuditEntry:
        """Record post-incident review by a different actor."""
        grant = self._grants.get(grant_id)
        if grant is None:
            raise BreakGlassError(f"Unknown break-glass grant: {grant_id!r}")
        if reviewer_id == grant.actor_id:
            raise BreakGlassError("Actor cannot review their own break-glass grant")
        ts = now or datetime.now(UTC)
        entry = BreakGlassAuditEntry(
            grant_id=grant_id,
            org_id=grant.org_id,
            actor_id=grant.actor_id,
            event="reviewed",
            reason=grant.reason,
            timestamp=ts,
            alert_sent=False,
            reviewer_id=reviewer_id,
        )
        self._emit_audit(entry)
        return entry

    @property
    def audit_log(self) -> tuple[BreakGlassAuditEntry, ...]:
        """Return immutable audit log of all break-glass events."""
        return tuple(self._audit_log)

    def _emit_audit(self, entry: BreakGlassAuditEntry, *, notify: bool = False) -> None:
        self._audit_log.append(entry)
        if notify and self._alert_hook is not None:
            self._alert_hook(entry)
