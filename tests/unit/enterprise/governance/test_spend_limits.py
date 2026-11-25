"""Unit tests for spend limits, alerts, and hard blocks on new work."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.enterprise.governance import (
    SpendLimit,
    SpendLimitExceededError,
    SpendLimitManager,
    SpendScope,
)


def test_emits_alert_and_blocks_new_work_when_limit_exceeded() -> None:
    mgr = SpendLimitManager()
    mgr.set_limit(
        SpendLimit(
            org_id="org-1",
            scope=SpendScope.team,
            scope_id="team-ml",
            limit_usd=Decimal("100.00"),
            warn_threshold_ratio=0.8,
        )
    )

    assert (
        mgr.record_spend("org-1", SpendScope.team, "team-ml", Decimal("50.00")) is None
    )
    alert = mgr.record_spend("org-1", SpendScope.team, "team-ml", Decimal("35.00"))
    assert alert is not None
    assert alert.spent_usd == Decimal("85.00")
    assert alert.ratio >= 0.8

    mgr.enforce_new_work(
        "org-1", SpendScope.team, "team-ml", estimated_usd=Decimal("10.00")
    )

    with pytest.raises(SpendLimitExceededError):
        mgr.enforce_new_work(
            "org-1", SpendScope.team, "team-ml", estimated_usd=Decimal("20.00")
        )

    mgr.record_spend("org-1", SpendScope.team, "team-ml", Decimal("15.00"))
    with pytest.raises(SpendLimitExceededError):
        mgr.enforce_new_work("org-1", SpendScope.team, "team-ml")
