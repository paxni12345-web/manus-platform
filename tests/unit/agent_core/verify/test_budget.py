"""Unit tests for VerificationBudgetPolicy risk-tiered Decimal allocation."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.agent_core.verify.budget import VerificationBudgetPolicy
from packages.agent_core.verify.checker_registry import CheckerMeta
from packages.contracts.verify import CheckerRisk


def test_allocate_respects_task_cap_and_risk_tiers() -> None:
    policy = VerificationBudgetPolicy()
    checkers = [
        CheckerMeta(id="c_low", risk=CheckerRisk.low),
        CheckerMeta(id="c_med", risk=CheckerRisk.medium),
        CheckerMeta(id="c_high", risk=CheckerRisk.high),
    ]
    cap = Decimal("0.10")
    alloc = policy.allocate(checkers, cap)

    assert alloc.task_cap_usd == cap
    assert alloc.total_allocated_usd <= cap
    assert alloc.per_checker_usd["c_high"] > alloc.per_checker_usd["c_med"]
    assert alloc.per_checker_usd["c_med"] > alloc.per_checker_usd["c_low"]


def test_can_afford_uses_exact_decimal_cap() -> None:
    assert VerificationBudgetPolicy.can_afford(
        Decimal("0.05"), Decimal("0.05"), Decimal("0.10")
    )
    assert not VerificationBudgetPolicy.can_afford(
        Decimal("0.05"), Decimal("0.050001"), Decimal("0.10")
    )


def test_negative_cap_raises_value_error() -> None:
    policy = VerificationBudgetPolicy()
    with pytest.raises(ValueError, match="non-negative"):
        policy.allocate([], Decimal("-1"))
