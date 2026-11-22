"""Unit tests for evals/lab/budget_guard.py cost ceiling and partial report."""

from __future__ import annotations

from evals.lab.budget_guard import BudgetGuard


def test_budget_guard_halts_and_returns_partial_report() -> None:
    guard = BudgetGuard(max_cost_usd=0.05)

    assert guard.record_task("T01", cost_usd=0.02, passed=True, score=1.0) is True
    assert guard.record_task("T02", cost_usd=0.02, passed=True, score=1.0) is True
    halted_before = guard.halted
    assert halted_before is False

    # T03 would push spent to 0.06 > 0.05
    assert guard.record_task("T03", cost_usd=0.02, passed=False, score=0.0) is False
    halted_after = guard.halted
    assert halted_after is True

    report = guard.partial_report()
    assert report.halted is True
    assert report.completed_tasks == 2
    assert report.spent_usd == 0.04
    assert [r["task_id"] for r in report.results] == ["T01", "T02"]
    assert report.halt_reason is not None
