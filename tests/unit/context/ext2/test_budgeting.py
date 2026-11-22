"""Tests for BudgetAllocator."""

from __future__ import annotations

from packages.context.ext2.budgeting import BudgetAllocator


def test_no_single_role_consumes_entire_budget() -> None:
    """Every role gets a bounded share and none can consume 100% of budget."""
    allocator = BudgetAllocator(
        total_budget=10_000,
        role_shares={"planner": 0.90, "executor": 0.05, "verifier": 0.05},
        max_single_role_share=0.60,
    )
    budgets = allocator.allocate()
    assert budgets["planner"].allocated_tokens <= 6_000
    assert budgets["executor"].allocated_tokens > 0
    assert budgets["verifier"].allocated_tokens > 0
    assert sum(b.allocated_tokens for b in budgets.values()) <= 10_000
