"""Tests for branch selector."""

from __future__ import annotations

from decimal import Decimal

from packages.contracts.sandbox_ext2 import BranchSpec, BranchState
from packages.sandbox.ext2.branching.selector import (
    BranchCandidate,
    select_best_branch,
)


def test_unverified_branch_not_selected_when_verified_option_exists() -> None:
    unverified_high = BranchCandidate(
        spec=BranchSpec(
            branch_id="branch-high-fail",
            task_id="task-sel",
            snapshot_id="snap-1",
            state=BranchState.completed,
            score=0.99,
            spent_usd=Decimal("0.100000"),
        ),
        verifier_passed=False,
    )
    verified_mid = BranchCandidate(
        spec=BranchSpec(
            branch_id="branch-mid-pass",
            task_id="task-sel",
            snapshot_id="snap-1",
            state=BranchState.completed,
            score=0.72,
            spent_usd=Decimal("0.200000"),
        ),
        verifier_passed=True,
    )

    winner = select_best_branch([unverified_high, verified_mid])
    assert winner.spec.branch_id == "branch-mid-pass"


def test_preferred_branch_honored() -> None:
    c1 = BranchCandidate(
        spec=BranchSpec(
            branch_id="branch-one",
            task_id="task-sel",
            snapshot_id="snap-1",
            state=BranchState.completed,
            score=0.5,
        ),
        verifier_passed=True,
    )
    c2 = BranchCandidate(
        spec=BranchSpec(
            branch_id="branch-two",
            task_id="task-sel",
            snapshot_id="snap-1",
            state=BranchState.completed,
            score=0.9,
        ),
        verifier_passed=True,
    )
    assert select_best_branch([c1, c2], preferred_branch_id="branch-one") is c1
