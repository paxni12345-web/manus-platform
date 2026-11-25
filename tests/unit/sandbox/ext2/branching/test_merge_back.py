"""Tests for merging winning branch back and cleaning up unselected branches."""

from __future__ import annotations

from decimal import Decimal

from packages.contracts.sandbox_ext2 import BranchState, SnapshotRef
from packages.sandbox.ext2.branching.branch_manager import BranchManager
from packages.sandbox.ext2.branching.fork import fork_branches
from packages.sandbox.ext2.branching.merge_back import merge_back


def test_unselected_branches_are_discarded_and_cleaned() -> None:
    ckpt = SnapshotRef(task_id="task-m", step_seq=1, storage_key="cow://task-m/1")
    b1, b2, b3 = fork_branches(ckpt, count=3, total_budget_usd=Decimal("1.500000"))

    mgr = BranchManager()
    for spec in (b1, b2, b3):
        mgr.register(spec)
        mgr.start(spec.branch_id)

    mgr.complete(
        b1.branch_id,
        score=0.4,
        verifier_passed=False,
        spent_usd=Decimal("0.1"),
        files={"result.txt": b"bad"},
    )
    mgr.complete(
        b2.branch_id,
        score=0.95,
        verifier_passed=True,
        spent_usd=Decimal("0.2"),
        files={"result.txt": b"good"},
    )
    mgr.cancel(b3.branch_id)

    res = merge_back(mgr, "task-m", b2.branch_id, {"keep.txt": b"base"})
    assert res.merged_files == {"keep.txt": b"base", "result.txt": b"good"}
    assert set(res.discarded_branch_ids) == {b1.branch_id, b3.branch_id}
    assert mgr.get(b2.branch_id).spec.state is BranchState.selected
    assert mgr.get(b1.branch_id).spec.state is BranchState.discarded
    assert mgr.get(b1.branch_id).files == {}
    assert mgr.get(b3.branch_id).spec.state is BranchState.discarded
