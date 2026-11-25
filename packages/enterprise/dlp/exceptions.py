"""Approved DLP policy exceptions with approver, reason, and expiration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from packages.contracts.enterprise import DlpScanPoint


@dataclass(frozen=True, slots=True)
class DlpException:
    """Time-bounded DLP exception approved for an org/user/category."""

    exception_id: str
    org_id: str
    category: str
    approver_id: str
    reason: str
    expires_at: datetime
    scan_point: DlpScanPoint | None = None
    user_id: str | None = None

    def is_active(self, now: datetime | None = None) -> bool:
        """Return True iff the exception has not expired."""
        ref = now or datetime.now(tz=UTC)
        return ref < self.expires_at


class ExceptionRegistry:
    """In-memory registry of approved DLP exceptions."""

    def __init__(self) -> None:
        self._items: list[DlpException] = []

    def grant(self, exc: DlpException) -> None:
        """Register an approved DLP exception."""
        if not exc.reason.strip():
            raise ValueError("DLP exception requires a non-empty reason")
        self._items.append(exc)

    def is_exempted(
        self,
        org_id: str,
        category: str,
        scan_point: DlpScanPoint,
        *,
        user_id: str | None = None,
        now: datetime | None = None,
    ) -> bool:
        """Return True if an active, non-expired exception covers this match."""
        ref = now or datetime.now(tz=UTC)
        for exc in self._items:
            if exc.org_id != org_id or not exc.is_active(ref):
                continue
            if exc.category not in {category, "*"}:
                continue
            if exc.scan_point is not None and exc.scan_point != scan_point:
                continue
            if exc.user_id is not None and exc.user_id != user_id:
                continue
            return True
        return False


__all__ = ["DlpException", "ExceptionRegistry"]
