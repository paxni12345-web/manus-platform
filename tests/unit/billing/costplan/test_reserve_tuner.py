"""Unit tests for packages/billing/costplan/reserve_tuner.py."""

from __future__ import annotations

from decimal import Decimal

from packages.billing.costplan.reserve_tuner import tune_reserve
from packages.contracts.costplan import CostEstimate


def test_reserve_tuner_covers_max_actual_without_overlocking() -> None:
    """Reserve is never below max_historical_actual_usd and avoids locking 2x max."""
    estimate = CostEstimate(
        min_usd=Decimal("0.40"),
        likely_usd=Decimal("0.60"),
        max_usd=Decimal("1.20"),
    )
    decision = tune_reserve(estimate, max_historical_actual_usd=Decimal("0.65"))
    assert decision.reserved_usd >= Decimal("0.65")
    assert decision.reserved_usd < estimate.max_usd

    floor_decision = tune_reserve(estimate, max_historical_actual_usd=Decimal("0.90"))
    assert floor_decision.reserved_usd == Decimal("0.900000")
