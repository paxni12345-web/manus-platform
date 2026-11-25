"""Background sweeper verifying legal hold integrity against deletions/expirations.

Callers: apps.worker.main and test_hold_sweeper.
Constraints: Emits alert if any record under active legal hold is missing or deleted.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from packages.contracts.common import utc_now
from packages.contracts.enterprise import LegalHold


@dataclass(frozen=True, slots=True)
class HoldAnomaly:
    """Detected integrity violation on a record covered by an active legal hold."""

    org_id: str
    hold_id: str
    record_id: str
    status: str
    detected_at: str


class HoldSweeper:
    """Sweeps active legal holds and alerts when covered data is deleted/expired."""

    def __init__(
        self,
        *,
        record_status_lookup: Callable[[str, str], dict[str, str]],
        on_anomaly: Callable[[HoldAnomaly], None] | None = None,
    ) -> None:
        self._lookup = record_status_lookup
        self._on_anomaly = on_anomaly
        self.alerts: list[HoldAnomaly] = []

    def sweep(self, holds: list[LegalHold]) -> list[HoldAnomaly]:
        """Inspect active holds and return any integrity anomalies found."""
        found: list[HoldAnomaly] = []
        for hold in holds:
            if not hold.active:
                continue
            statuses = self._lookup(hold.org_id, hold.hold_id)
            for record_id, status in statuses.items():
                if status in {"deleted", "expired", "missing"}:
                    anomaly = HoldAnomaly(
                        org_id=hold.org_id,
                        hold_id=hold.hold_id,
                        record_id=record_id,
                        status=status,
                        detected_at=utc_now().isoformat(),
                    )
                    found.append(anomaly)
                    self.alerts.append(anomaly)
                    if self._on_anomaly is not None:
                        self._on_anomaly(anomaly)
        return found


__all__ = ["HoldAnomaly", "HoldSweeper"]
