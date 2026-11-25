"""Unit tests for apps/worker/branch_worker.py."""

from __future__ import annotations

from decimal import Decimal

import pytest

from apps.worker.branch_worker import BranchOutcome, BranchWorker
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.sandbox_ext2 import BranchSpec, BranchState


@pytest.mark.asyncio
async def test_branch_worker_isolates_failures_and_ranks_completed() -> None:
    """A failing branch must not prevent sibling branches from completing."""

    async def runner(spec: BranchSpec) -> BranchOutcome:
        if spec.branch_id == "br_fail":
            raise RuntimeError("boom in branch")
        if spec.branch_id == "br_high":
            return BranchOutcome(
                branch_id=spec.branch_id,
                score=0.92,
                spent_usd=Decimal("0.200000"),
            )
        return BranchOutcome(
            branch_id=spec.branch_id,
            score=0.65,
            spent_usd=Decimal("0.150000"),
        )

    worker = BranchWorker(runner=runner, max_concurrency=3)
    specs = [
        BranchSpec(
            branch_id="br_low",
            task_id="task_1",
            snapshot_id="snap_1",
            budget_usd=Decimal("0.300000"),
        ),
        BranchSpec(
            branch_id="br_fail",
            task_id="task_1",
            snapshot_id="snap_1",
            budget_usd=Decimal("0.300000"),
        ),
        BranchSpec(
            branch_id="br_high",
            task_id="task_1",
            snapshot_id="snap_1",
            budget_usd=Decimal("0.300000"),
        ),
    ]

    results = await worker.run_branches(specs, total_budget_usd=Decimal("1.000000"))
    assert [r.branch_id for r in results] == ["br_high", "br_low", "br_fail"]
    assert results[0].state == BranchState.completed
    assert results[1].state == BranchState.completed
    assert results[2].state == BranchState.failed


@pytest.mark.asyncio
async def test_branch_worker_enforces_total_budget_ceiling() -> None:
    """Exceeding total_budget_usd raises AppError(QUOTA_EXCEEDED) before running."""

    async def runner(spec: BranchSpec) -> BranchOutcome:
        return BranchOutcome(branch_id=spec.branch_id, score=1.0)

    worker = BranchWorker(runner=runner)
    specs = [
        BranchSpec(
            branch_id="br_01",
            task_id="task_1",
            snapshot_id="snap_1",
            budget_usd=Decimal("0.600000"),
        ),
        BranchSpec(
            branch_id="br_02",
            task_id="task_1",
            snapshot_id="snap_1",
            budget_usd=Decimal("0.600000"),
        ),
    ]
    with pytest.raises(AppError) as exc_info:
        await worker.run_branches(specs, total_budget_usd=Decimal("1.000000"))
    assert exc_info.value.code == ErrorCode.QUOTA_EXCEEDED
