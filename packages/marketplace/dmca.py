"""DMCA / copyright takedown & counter-notice workflow with timeline and audit trail."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from packages.contracts.common import new_ulid, utc_now


class DmcaStatus(StrEnum):
    """Lifecycle states of a copyright takedown / counter-notice case."""

    notice_received = "notice_received"
    takedown_executed = "takedown_executed"
    counter_notice_received = "counter_notice_received"
    reinstated = "reinstated"
    closed = "closed"


@dataclass(frozen=True)
class DmcaAuditEntry:
    """Immutable timeline event for a DMCA case."""

    timestamp: datetime
    actor_id: str
    action: str
    note: str


@dataclass(frozen=True)
class DmcaCase:
    """Copyright notice and counter-notice record with full audit history."""

    id: str
    listing_id: str
    claimant_id: str
    reason: str
    status: DmcaStatus
    timeline: tuple[DmcaAuditEntry, ...]


@dataclass
class DmcaService:
    """Manages DMCA notices, takedowns, counter-notices, and audit timelines."""

    _cases: dict[str, DmcaCase] = field(default_factory=dict)

    def file_takedown(
        self, *, listing_id: str, claimant_id: str, reason: str
    ) -> DmcaCase:
        """Open a DMCA case upon receiving a takedown notice."""
        if not reason.strip():
            raise ValueError("DMCA reason is required")
        case_id = new_ulid()
        entry = DmcaAuditEntry(
            timestamp=utc_now(),
            actor_id=claimant_id,
            action="notice_received",
            note=reason,
        )
        case = DmcaCase(
            id=case_id,
            listing_id=listing_id,
            claimant_id=claimant_id,
            reason=reason,
            status=DmcaStatus.notice_received,
            timeline=(entry,),
        )
        self._cases[case_id] = case
        return case

    def execute_takedown(
        self, case_id: str, *, operator_id: str, note: str
    ) -> DmcaCase:
        """Transition case to takedown_executed and append audit entry."""
        return self._append(
            case_id,
            status=DmcaStatus.takedown_executed,
            actor_id=operator_id,
            action="takedown_executed",
            note=note,
        )

    def file_counter_notice(
        self, case_id: str, *, owner_id: str, statement: str
    ) -> DmcaCase:
        """Record creator counter-notice in the case timeline."""
        return self._append(
            case_id,
            status=DmcaStatus.counter_notice_received,
            actor_id=owner_id,
            action="counter_notice_received",
            note=statement,
        )

    def reinstate(self, case_id: str, *, operator_id: str, note: str) -> DmcaCase:
        """Reinstate listing after counter-notice waiting period."""
        return self._append(
            case_id,
            status=DmcaStatus.reinstated,
            actor_id=operator_id,
            action="reinstated",
            note=note,
        )

    def get_case(self, case_id: str) -> DmcaCase:
        """Return a DMCA case by ID."""
        return self._cases[case_id]

    def _append(
        self,
        case_id: str,
        *,
        status: DmcaStatus,
        actor_id: str,
        action: str,
        note: str,
    ) -> DmcaCase:
        prev = self._cases[case_id]
        entry = DmcaAuditEntry(
            timestamp=utc_now(), actor_id=actor_id, action=action, note=note
        )
        updated = DmcaCase(
            id=prev.id,
            listing_id=prev.listing_id,
            claimant_id=prev.claimant_id,
            reason=prev.reason,
            status=status,
            timeline=(*prev.timeline, entry),
        )
        self._cases[case_id] = updated
        return updated
