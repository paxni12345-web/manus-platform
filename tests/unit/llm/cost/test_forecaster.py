"""Unit tests for TaskCostForecaster."""

from __future__ import annotations

from decimal import Decimal

from packages.llm.cost.forecaster import TaskCostForecaster


def test_forecaster_interval_covers_majority_of_actual_samples() -> None:
    forecaster = TaskCostForecaster()
    history = [
        Decimal("0.01"),
        Decimal("0.02"),
        Decimal("0.03"),
        Decimal("0.04"),
        Decimal("0.05"),
        Decimal("0.06"),
        Decimal("0.07"),
        Decimal("0.08"),
        Decimal("0.09"),
        Decimal("0.10"),
    ]
    forecaster.seed_history("code_fix", history)
    fc = forecaster.forecast("code_fix")

    covered = sum(1 for x in history if fc.min_usd <= x <= fc.max_usd)
    assert covered / len(history) >= 0.80
    assert fc.min_usd <= fc.expected_usd <= fc.max_usd
