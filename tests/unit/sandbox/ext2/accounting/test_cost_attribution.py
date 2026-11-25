"""Tests for sandbox cost attribution across tasks, branches, and users."""

from __future__ import annotations

from decimal import Decimal

from packages.sandbox.ext2.accounting.cost_attribution import CostAttributionLedger
from packages.sandbox.ext2.accounting.usage_meter import UsageSummary


def test_cancelled_branch_charges_only_actual_usage() -> None:
    ledger = CostAttributionLedger()
    cancelled_usage = UsageSummary(
        sandbox_id="sbx-b1",
        cpu_core_seconds=10.0,
        memory_gb_seconds=20.0,
        disk_gb_seconds=0.0,
        gpu_seconds=0.0,
        network_mb=0.0,
    )
    full_usage = UsageSummary(
        sandbox_id="sbx-b2",
        cpu_core_seconds=100.0,
        memory_gb_seconds=200.0,
        disk_gb_seconds=0.0,
        gpu_seconds=0.0,
        network_mb=0.0,
    )

    rec_cancel = ledger.attribute(
        cancelled_usage,
        task_id="task-c",
        user_id="user-1",
        branch_id="branch-1",
        cancelled=True,
    )
    rec_full = ledger.attribute(
        full_usage,
        task_id="task-c",
        user_id="user-1",
        branch_id="branch-2",
        cancelled=False,
    )

    assert rec_cancel.cancelled is True
    assert rec_cancel.cost_usd == Decimal("0.000200")
    assert rec_full.cost_usd == Decimal("0.002000")
    assert ledger.total_for_branch("branch-1") == Decimal("0.000200")
    assert ledger.total_for_task("task-c") == Decimal("0.002200")
    assert ledger.total_for_user("user-1") == Decimal("0.002200")
