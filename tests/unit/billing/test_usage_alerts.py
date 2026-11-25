"""Unit tests for `packages.billing.usage_alerts`."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.billing.usage_alerts import UsageAlertEvaluator
from packages.contracts.errors import AppError, ErrorCode


def test_usage_alerts_fire_once_per_threshold_and_enforce_caps() -> None:
    """80% and 100% alerts fire once each per period; caps block overages."""
    evaluator = UsageAlertEvaluator()
    limit = Decimal("1000")

    assert (
        evaluator.evaluate(
            "u1", period_key="2026-11", used_credits=Decimal("799"), limit_credits=limit
        )
        == []
    )

    first_80 = evaluator.evaluate(
        "u1", period_key="2026-11", used_credits=Decimal("800"), limit_credits=limit
    )
    assert [a.threshold_pct for a in first_80] == [80]

    # Repeated check at 85% does not re-fire 80%
    assert (
        evaluator.evaluate(
            "u1", period_key="2026-11", used_credits=Decimal("850"), limit_credits=limit
        )
        == []
    )

    at_100 = evaluator.evaluate(
        "u1", period_key="2026-11", used_credits=Decimal("1000"), limit_credits=limit
    )
    assert [a.threshold_pct for a in at_100] == [100]

    # New period resets alert state
    next_period = evaluator.evaluate(
        "u1", period_key="2026-12", used_credits=Decimal("1000"), limit_credits=limit
    )
    assert [a.threshold_pct for a in next_period] == [80, 100]

    evaluator.set_cap("u1", daily_cap=Decimal("50"), monthly_cap=Decimal("500"))
    evaluator.check_caps("u1", daily_used=Decimal("50"), monthly_used=Decimal("200"))
    with pytest.raises(AppError) as err:
        evaluator.check_caps(
            "u1", daily_used=Decimal("51"), monthly_used=Decimal("200")
        )
    assert err.value.code == ErrorCode.QUOTA_EXCEEDED
