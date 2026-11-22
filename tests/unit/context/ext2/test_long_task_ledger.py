"""Tests for LongTaskLedger."""

from __future__ import annotations

from decimal import Decimal

from packages.context.ext2.long_task_ledger import LongTaskLedger


def test_long_task_ledger_renders_scannable_summary() -> None:
    """Ledger summary presents goal, progress, findings, questions, and cost."""
    ledger = LongTaskLedger(
        task_id="task-long-01",
        goal="Migrate 50 endpoints to v2 contract",
        cost_usd=Decimal("1.45"),
    )
    ledger.record_step("Migrated auth endpoints", tokens=1200)
    ledger.add_finding("Legacy client sends naive timestamps")
    ledger.add_question("Should v1 stay deprecated for 30 days?")

    rendered = ledger.render_summary()
    assert "Migrate 50 endpoints to v2 contract" in rendered
    assert "Migrated auth endpoints" in rendered
    assert "Legacy client sends naive timestamps" in rendered
    assert "$1.45" in rendered
