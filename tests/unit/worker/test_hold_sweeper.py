"""Unit tests for HoldSweeper: detects deleted/expired records under active hold."""

from __future__ import annotations

from apps.worker.hold_sweeper import HoldAnomaly, HoldSweeper
from packages.contracts.enterprise import LegalHold


def test_hold_sweeper_alerts_on_deleted_or_expired_held_data() -> None:
    """Active hold with deleted/expired record alerts; released hold is skipped."""
    emitted: list[HoldAnomaly] = []
    sweeper = HoldSweeper(
        record_status_lookup=lambda _org, hold_id: (
            {"rec-1": "intact", "rec-2": "deleted", "rec-3": "expired"}
            if hold_id == "hold-active"
            else {"rec-9": "deleted"}
        ),
        on_anomaly=emitted.append,
    )

    holds = [
        LegalHold(
            hold_id="hold-active",
            org_id="org-1",
            reason="Investigation",
            created_by="legal-1",
            active=True,
        ),
        LegalHold(
            hold_id="hold-released",
            org_id="org-1",
            reason="Closed matter",
            created_by="legal-1",
            active=False,
        ),
    ]

    anomalies = sweeper.sweep(holds)
    assert [(a.record_id, a.status) for a in anomalies] == [
        ("rec-2", "deleted"),
        ("rec-3", "expired"),
    ]
    assert len(emitted) == 2
