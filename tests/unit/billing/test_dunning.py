"""Unit tests for `packages.billing.dunning`."""

from __future__ import annotations

from datetime import timedelta

from packages.billing.dunning import DunningService, DunningStage
from packages.contracts.common import utc_now


def test_dunning_timeline_progression_and_recovery() -> None:
    """Dunning progresses warned -> downgraded (3d) -> suspended (7d) -> ok."""
    svc = DunningService(downgrade_after_days=3, suspend_after_days=7)
    t0 = utc_now()

    s0 = svc.record_payment_failed("u1", at=t0)
    assert s0.stage == DunningStage.warned
    assert s0.failure_count == 1

    s1 = svc.refresh("u1", now=t0 + timedelta(days=2))
    assert s1.stage == DunningStage.warned

    s2 = svc.refresh("u1", now=t0 + timedelta(days=3))
    assert s2.stage == DunningStage.downgraded

    s3 = svc.refresh("u1", now=t0 + timedelta(days=7))
    assert s3.stage == DunningStage.suspended

    s4 = svc.record_payment_succeeded("u1")
    assert s4.stage == DunningStage.ok
    assert s4.failure_count == 0
