"""Legal hold custodian roster, hold notices, and acknowledgment tracking."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from packages.contracts.enterprise import CustodianAck
from packages.enterprise.legal.legal_hold import LegalHoldRegistry


@dataclass(frozen=True, slots=True)
class CustodianNotice:
    """Notification sent to a custodian about a legal hold."""

    notice_id: str
    hold_id: str
    custodian_id: str
    sent_at: datetime
    acknowledged: bool = False


class CustodianManager:
    """Manages custodian hold notices and acknowledgment tracking."""

    def __init__(self, registry: LegalHoldRegistry) -> None:
        self._registry = registry
        self._notices: dict[tuple[str, str], CustodianNotice] = {}

    def notify_custodian(
        self, *, notice_id: str, hold_id: str, custodian_id: str
    ) -> CustodianNotice:
        """Issue a legal hold notice to a custodian."""
        if self._registry.get_hold(hold_id) is None:
            raise KeyError(f"Unknown legal hold '{hold_id}'")
        notice = CustodianNotice(
            notice_id=notice_id,
            hold_id=hold_id,
            custodian_id=custodian_id,
            sent_at=datetime.now(tz=UTC),
            acknowledged=False,
        )
        self._notices[(hold_id, custodian_id)] = notice
        return notice

    def acknowledge(
        self, *, hold_id: str, custodian_id: str, note: str = ""
    ) -> CustodianAck:
        """Record a custodian's acknowledgment on both notice and LegalHold."""
        ack = CustodianAck(
            custodian_id=custodian_id,
            acknowledged_at=datetime.now(tz=UTC),
            note=note,
        )
        self._registry.add_custodian_ack(hold_id, ack)
        existing = self._notices.get((hold_id, custodian_id))
        if existing is not None:
            self._notices[(hold_id, custodian_id)] = CustodianNotice(
                notice_id=existing.notice_id,
                hold_id=existing.hold_id,
                custodian_id=existing.custodian_id,
                sent_at=existing.sent_at,
                acknowledged=True,
            )
        return ack

    def pending_custodians(self, hold_id: str) -> list[str]:
        """Return custodian IDs who have been notified but have not acknowledged."""
        return [
            cid
            for (hid, cid), notice in self._notices.items()
            if hid == hold_id and not notice.acknowledged
        ]


__all__ = ["CustodianManager", "CustodianNotice"]
