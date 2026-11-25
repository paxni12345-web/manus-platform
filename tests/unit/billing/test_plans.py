"""Unit tests for `packages.billing.plans`."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.billing.plans import (
    DEFAULT_PLANS,
    get_plan,
    list_plans,
    plan_supports_feature,
)
from packages.contracts.errors import AppError, ErrorCode


def test_default_plans_complete_and_ordered() -> None:
    """All four tiers exist with monotonic credits, prices, and limits."""
    plans = list_plans()
    assert [p.id for p in plans] == ["free", "pro", "team", "enterprise"]
    assert set(DEFAULT_PLANS.keys()) == {"free", "pro", "team", "enterprise"}

    for prev, curr in zip(plans, plans[1:], strict=False):
        assert curr.monthly_credits > prev.monthly_credits
        assert curr.monthly_price_usd > prev.monthly_price_usd
        assert curr.limits["max_concurrent_tasks"] > prev.limits["max_concurrent_tasks"]


def test_get_plan_and_features() -> None:
    """get_plan returns Plan or raises VALIDATION_ERROR; features match tiers."""
    ent = get_plan("enterprise")
    assert ent.monthly_credits == Decimal("150000")
    assert plan_supports_feature("enterprise", "sso_scim") is True
    assert plan_supports_feature("free", "sso_scim") is False

    with pytest.raises(AppError) as exc:
        get_plan("nonexistent")
    assert exc.value.code == ErrorCode.VALIDATION_ERROR
