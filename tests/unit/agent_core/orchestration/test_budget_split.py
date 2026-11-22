"""Unit tests for packages/agent_core/orchestration/budget_split.py."""

from __future__ import annotations

from decimal import Decimal

from packages.agent_core.orchestration.budget_split import split_budget


def test_budget_split_sum_does_not_exceed_parent() -> None:
    alloc = split_budget(Decimal("1.00"), 7, reserve_ratio=Decimal("0.15"))
    assert len(alloc.child_budgets_usd) == 7
    assert alloc.parent_reserve_usd == Decimal("0.1500")
    assert alloc.total_allocated_usd <= Decimal("1.00")
