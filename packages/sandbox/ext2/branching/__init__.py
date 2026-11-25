"""Parallel sandbox branching, selection, and merge-back subsystem."""

from __future__ import annotations

from packages.sandbox.ext2.branching.branch_manager import BranchManager
from packages.sandbox.ext2.branching.fork import (
    BranchBudgetExceededError,
    fork_branches,
)
from packages.sandbox.ext2.branching.merge_back import MergeResult, merge_back
from packages.sandbox.ext2.branching.selector import (
    BranchCandidate,
    NoViableBranchError,
    select_best_branch,
)

__all__ = [
    "BranchBudgetExceededError",
    "BranchCandidate",
    "BranchManager",
    "MergeResult",
    "NoViableBranchError",
    "fork_branches",
    "merge_back",
    "select_best_branch",
]
