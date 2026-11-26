"""Internal support team audit log search and export with self-auditing.

Callers: Security compliance reviewers and support team leads.
Constraints: Every search and export operation itself records an audit event.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode


@dataclass(frozen=True, slots=True)
class SupportAuditEvent:
    """Recorded internal support action against a customer account."""

    event_id: str
    actor_id: str
    action: str
    target_account: str
    ticket_id: str
    detail: str
    occurred_at: datetime


class SupportAuditViewer:
    """Stores, searches, and exports support team audit logs while logging all reads."""

    def __init__(self) -> None:
        self._events: list[SupportAuditEvent] = []

    def record(
        self,
        *,
        actor_id: str,
        action: str,
        target_account: str,
        ticket_id: str = "",
        detail: str = "",
        now: datetime | None = None,
    ) -> SupportAuditEvent:
        """Append an immutable support audit event."""
        if not actor_id.strip() or not action.strip():
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "actor_id and action are required"
            )
        ev = SupportAuditEvent(
            event_id=new_ulid(),
            actor_id=actor_id.strip(),
            action=action.strip(),
            target_account=target_account.strip(),
            ticket_id=ticket_id.strip(),
            detail=detail.strip(),
            occurred_at=now or utc_now(),
        )
        self._events.append(ev)
        return ev

    def search(
        self,
        *,
        viewer_id: str,
        actor_id: str | None = None,
        target_account: str | None = None,
        action: str | None = None,
        now: datetime | None = None,
    ) -> list[SupportAuditEvent]:
        """Search audit events and record the search itself in the audit log."""
        if not viewer_id.strip():
            raise AppError(ErrorCode.VALIDATION_ERROR, "viewer_id is required")
        snapshot = list(self._events)
        matches = [
            ev
            for ev in snapshot
            if (actor_id is None or ev.actor_id == actor_id)
            and (target_account is None or ev.target_account == target_account)
            and (action is None or ev.action == action)
        ]
        self.record(
            actor_id=viewer_id,
            action="audit_search",
            target_account=target_account or "*",
            detail=(
                f"actor={actor_id or '*'} action={action or '*'} hits={len(matches)}"
            ),
            now=now,
        )
        return matches

    def export_json(
        self,
        *,
        viewer_id: str,
        target_account: str | None = None,
        now: datetime | None = None,
    ) -> str:
        """Export matching audit events as JSON and record the export event."""
        if not viewer_id.strip():
            raise AppError(ErrorCode.VALIDATION_ERROR, "viewer_id is required")
        snapshot = [
            ev
            for ev in self._events
            if target_account is None or ev.target_account == target_account
        ]
        self.record(
            actor_id=viewer_id,
            action="audit_export",
            target_account=target_account or "*",
            detail=f"exported={len(snapshot)}",
            now=now,
        )
        return json.dumps(
            [
                {
                    "event_id": ev.event_id,
                    "actor_id": ev.actor_id,
                    "action": ev.action,
                    "target_account": ev.target_account,
                    "ticket_id": ev.ticket_id,
                    "detail": ev.detail,
                    "occurred_at": ev.occurred_at.isoformat(),
                }
                for ev in snapshot
            ]
        )


__all__ = ["SupportAuditEvent", "SupportAuditViewer"]
