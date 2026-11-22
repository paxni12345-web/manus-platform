"""Unit tests for packages/billing/costplan/run_ledger.py."""

from __future__ import annotations

from decimal import Decimal

from packages.billing.costplan.run_ledger import RunLedger


def test_run_ledger_sum_matches_billing_total() -> None:
    """RunLedger actual total reconciles exactly with billed total."""
    ledger = RunLedger(task_id="task-01")
    ledger.record_step(
        step_seq=1,
        label="web_search",
        kind="browser",
        estimated_usd=Decimal("0.020000"),
        actual_usd=Decimal("0.018500"),
    )
    ledger.record_step(
        step_seq=2,
        label="synthesize",
        kind="llm",
        estimated_usd=Decimal("0.050000"),
        actual_usd=Decimal("0.061500"),
    )

    assert ledger.total_estimated() == Decimal("0.070000")
    assert ledger.total_actual() == Decimal("0.080000")
    assert ledger.variance_usd() == Decimal("0.010000")
    assert ledger.reconcile_with_billing(Decimal("0.080000")) is True
    assert ledger.reconcile_with_billing(Decimal("0.080001")) is False
