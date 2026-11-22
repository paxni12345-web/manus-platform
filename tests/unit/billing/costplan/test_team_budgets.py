"""Unit tests for packages/billing/costplan/team_budgets.py."""

from __future__ import annotations

from decimal import Decimal

from packages.billing.costplan.team_budgets import (
    TeamBudgetPolicy,
    evaluate_team_budget,
)


def test_team_budget_blocks_new_tasks_when_exceeded() -> None:
    """Exceeding team monthly cap blocks new tasks when block_on_exceed is True."""
    policy = TeamBudgetPolicy(
        team_id="team-alpha",
        monthly_cap_usd=Decimal("100.00"),
        warn_at_pct=Decimal("80"),
        block_on_exceed=True,
    )

    warn_status = evaluate_team_budget(
        policy, spent_usd=Decimal("85.00"), pending_usd=Decimal("5.00")
    )
    assert warn_status.warning_triggered is True
    assert warn_status.blocked is False

    blocked_status = evaluate_team_budget(
        policy, spent_usd=Decimal("95.00"), pending_usd=Decimal("10.00")
    )
    assert blocked_status.blocked is True
    assert blocked_status.reason == "team_budget_exceeded"
