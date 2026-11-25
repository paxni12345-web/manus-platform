"""Tests for branch forking and budget cap enforcement."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.sandbox_ext2 import BranchState, SnapshotRef
from packages.sandbox.ext2.branching.fork import (
    BranchBudgetExceededError,
    fork_branches,
)


def test_total_branch_budget_never_exceeds_cap() -> None:
    ckpt = SnapshotRef(task_id="task-1", step_seq=4, storage_key="cow://task-1/4")
    branches = fork_branches(
        ckpt,
        count=3,
        total_budget_usd=Decimal("1.000000"),
    )
    assert len(branches) == 3
    assert all(b.state is BranchState.pending for b in branches)
    assert sum(b.budget_usd for b in branches) <= Decimal("1.000000")


def test_explicit_per_branch_budget_over_cap_raises() -> None:
    ckpt = SnapshotRef(task_id="task-1", step_seq=4, storage_key="cow://task-1/4")
    with pytest.raises(BranchBudgetExceededError):
        fork_branches(
            ckpt,
            count=3,
            total_budget_usd=Decimal("1.000000"),
            per_branch_budget_usd=Decimal("0.400000"),
        )
