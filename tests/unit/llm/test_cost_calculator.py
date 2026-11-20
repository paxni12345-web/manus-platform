"""Unit tests for packages/llm/cost_calculator.py."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.config.model_catalog import UnknownModelError
from packages.contracts.llm import Usage
from packages.llm.cost_calculator import CostCalculator, calculate_usage_cost


@pytest.mark.unit
def test_cost_calculator_exact_decimal_with_cache_read_and_write() -> None:
    """Computes exact 6-dp Decimal pricing including cache read/write tokens."""
    calc = CostCalculator()
    usage = Usage(
        tokens_in=100_000,
        tokens_out=20_000,
        cache_read_tokens=500_000,
        cache_write_tokens=40_000,
    )
    # claude-sonnet-4-6 rates ($/1M): in=3.00, out=15.00, read=0.30, write=3.75
    # in=0.300000, out=0.300000, cache_read=0.150000, write=0.150000 => 0.900000
    breakdown = calc.calculate_breakdown("claude-sonnet-4-6", usage)

    assert isinstance(breakdown.total_cost_usd, Decimal)
    assert breakdown.input_cost_usd == Decimal("0.300000")
    assert breakdown.output_cost_usd == Decimal("0.300000")
    assert breakdown.cache_read_cost_usd == Decimal("0.150000")
    assert breakdown.cache_write_cost_usd == Decimal("0.150000")
    assert breakdown.total_cost_usd == Decimal("0.900000")
    # Savings = 500k * (3.00 - 0.30) / 1M = 1.350000
    assert breakdown.cache_savings_usd == Decimal("1.350000")


@pytest.mark.unit
def test_cost_calculator_precision_rounding_and_estimate_max() -> None:
    """Rounds half-up to 6 decimal places across small token counts."""
    calc = CostCalculator()
    # gemini-2.5-flash ($/1M): in=0.15, out=0.60, cache_read=0.0375
    # 100 in -> 0.000015, 100 out -> 0.000060, 100 cache_read -> 0.00000375 => 0.000079
    cost = calculate_usage_cost(
        "gemini-2.5-flash",
        Usage(tokens_in=100, tokens_out=100, cache_read_tokens=100),
    )
    assert cost == Decimal("0.000079")

    # claude-opus-4-6 ($/1M): in=15.00, out=75.00 => 2000 in (0.03) + 1000 out (0.075)
    assert calc.estimate_max_cost("claude-opus-4-6", 2_000, 1_000) == Decimal(
        "0.105000"
    )


@pytest.mark.unit
def test_cost_calculator_unknown_model_behavior() -> None:
    """Unknown models raise by default and return 0.000000 when allow_unknown=True."""
    calc = CostCalculator()
    usage = Usage(tokens_in=1_000, tokens_out=500)

    with pytest.raises(UnknownModelError):
        calc.calculate_cost("nonexistent-model", usage)

    assert calc.calculate_cost(
        "nonexistent-model", usage, allow_unknown=True
    ) == Decimal("0.000000")
    bd = calc.calculate_breakdown("nonexistent-model", usage, allow_unknown=True)
    assert bd.total_cost_usd == Decimal("0.000000")
