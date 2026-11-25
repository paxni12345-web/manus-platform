"""Unit tests for packages.agent_core.multi.cost_attribution."""

from __future__ import annotations

from decimal import Decimal

from packages.agent_core.multi.cost_attribution import CostAttributionLedger


def test_agent_and_role_costs_sum_to_task_total() -> None:
    """Sum of per-agent and per-role costs matches the task total."""
    ledger = CostAttributionLedger()
    ledger.record(
        agent_id="ag_1",
        role="researcher",
        input_tokens=1000,
        output_tokens=300,
        cost_usd=Decimal("0.012500"),
    )
    ledger.record(
        agent_id="ag_2",
        role="coder",
        input_tokens=2000,
        output_tokens=800,
        cost_usd=Decimal("0.037500"),
    )
    ledger.record(
        agent_id="ag_3",
        role="researcher",
        input_tokens=500,
        output_tokens=100,
        cost_usd=Decimal("0.005000"),
    )

    expected = Decimal("0.055000")
    assert ledger.total_cost_usd() == expected
    assert ledger.matches_task_total(expected) is True
    assert sum(ledger.by_agent().values(), Decimal("0")) == expected
    by_role = ledger.by_role()
    assert by_role["researcher"].cost_usd == Decimal("0.017500")
    assert by_role["coder"].cost_usd == Decimal("0.037500")
