"""Unit tests for packages/billing/costplan/budget_negotiator.py."""

from __future__ import annotations

from decimal import Decimal

from packages.billing.costplan.budget_negotiator import BudgetNegotiator
from packages.contracts.costplan import BudgetChoice, BudgetDecision


def test_budget_negotiator_never_exceeds_cap_without_approval() -> None:
    """Execution pauses before exceeding cap and only resumes on explicit approval."""
    negotiator = BudgetNegotiator()

    paused = negotiator.check_before_step(
        current_spend_usd=Decimal("0.85"),
        next_step_estimate_usd=Decimal("0.30"),
        cap_usd=Decimal("1.00"),
    )
    assert paused.should_pause is True
    assert paused.effective_cap_usd == Decimal("1.00")
    assert BudgetChoice.increase_budget in paused.options
    assert BudgetChoice.reduce_scope in paused.options
    assert BudgetChoice.stop in paused.options

    approved_raise = negotiator.check_before_step(
        current_spend_usd=Decimal("0.85"),
        next_step_estimate_usd=Decimal("0.30"),
        cap_usd=Decimal("1.00"),
        decision=BudgetDecision(
            choice=BudgetChoice.increase_budget,
            new_budget_usd=Decimal("1.50"),
            approved_by="u1",
        ),
    )
    assert approved_raise.should_pause is False
    assert approved_raise.effective_cap_usd == Decimal("1.50")

    reduced = negotiator.check_before_step(
        current_spend_usd=Decimal("0.85"),
        next_step_estimate_usd=Decimal("0.30"),
        cap_usd=Decimal("1.00"),
        decision=BudgetDecision(choice=BudgetChoice.reduce_scope, approved_by="u1"),
    )
    assert reduced.should_pause is False
