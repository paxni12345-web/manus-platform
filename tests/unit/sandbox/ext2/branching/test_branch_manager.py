"""Tests for branch manager lifecycle and isolated cancellation."""

from __future__ import annotations

from decimal import Decimal

from packages.contracts.sandbox_ext2 import BranchState, SnapshotRef
from packages.sandbox.ext2.branching.branch_manager import BranchManager
from packages.sandbox.ext2.branching.fork import fork_branches


def test_cancelling_one_branch_does_not_affect_siblings() -> None:
    ckpt = SnapshotRef(task_id="task-iso", step_seq=2, storage_key="cow://task-iso/2")
    b1, b2 = fork_branches(ckpt, count=2, total_budget_usd=Decimal("1.000000"))

    mgr = BranchManager()
    mgr.register(b1)
    mgr.register(b2)
    mgr.start(b1.branch_id)
    mgr.start(b2.branch_id)

    mgr.cancel(b1.branch_id, spent_usd=Decimal("0.100000"))
    mgr.complete(
        b2.branch_id,
        score=0.9,
        verifier_passed=True,
        spent_usd=Decimal("0.250000"),
        files={"out.txt": b"ok"},
    )

    assert mgr.get(b1.branch_id).spec.state is BranchState.cancelled
    assert mgr.get(b2.branch_id).spec.state is BranchState.completed
    assert mgr.total_spent("task-iso") == Decimal("0.350000")
