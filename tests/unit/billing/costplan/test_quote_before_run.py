"""Unit tests for packages/billing/costplan/quote_before_run.py."""

from __future__ import annotations

from decimal import Decimal

from packages.billing.costplan.quote_before_run import QuoteGate, QuotePolicy
from packages.contracts.costplan import BudgetChoice, BudgetDecision, CostEstimate


def _estimate(likely: str) -> CostEstimate:
    val = Decimal(likely)
    return CostEstimate(
        min_usd=val * Decimal("0.8"), likely_usd=val, max_usd=val * Decimal("1.3")
    )


def test_expensive_task_blocked_until_user_responds_unless_exempt() -> None:
    """Expensive tasks cannot start without user decision or exempt policy."""
    gate = QuoteGate()
    policy = QuotePolicy(
        expensive_threshold_usd=Decimal("1.00"),
        exempt_user_ids=frozenset({"vip-user"}),
    )
    expensive = _estimate("2.50")

    pending = gate.evaluate(expensive, user_id="u1", policy=policy)
    assert pending.requires_approval is True
    assert pending.can_start is False

    approved = gate.evaluate(
        expensive,
        user_id="u1",
        policy=policy,
        decision=BudgetDecision(choice=BudgetChoice.proceed, approved_by="u1"),
    )
    assert approved.can_start is True

    declined = gate.evaluate(
        expensive,
        user_id="u1",
        policy=policy,
        decision=BudgetDecision(choice=BudgetChoice.stop, approved_by="u1"),
    )
    assert declined.can_start is False

    exempt = gate.evaluate(expensive, user_id="vip-user", policy=policy)
    assert exempt.requires_approval is False
    assert exempt.can_start is True
