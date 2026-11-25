"""Fork N isolated sandbox branches from a single checkpoint within a budget cap."""

from __future__ import annotations

from decimal import Decimal

from packages.contracts.common import Money, new_ulid
from packages.contracts.sandbox_ext2 import BranchSpec, BranchState, SnapshotRef


class BranchBudgetExceededError(ValueError):
    """Raised when requested branch budgets exceed the configured total cap."""


def fork_branches(
    checkpoint: SnapshotRef,
    count: int,
    *,
    total_budget_usd: Money,
    per_branch_budget_usd: Money | None = None,
    max_steps: int = 25,
    labels: list[str] | None = None,
    parent_id: str | None = None,
) -> list[BranchSpec]:
    """Fork ``count`` branches from ``checkpoint`` enforcing total budget cap."""
    if count < 1:
        raise ValueError("count must be at least 1")
    if total_budget_usd < Decimal("0"):
        raise ValueError("total_budget_usd must be non-negative")
    if labels is not None and len(labels) != count:
        raise ValueError("labels length must match count")

    if per_branch_budget_usd is None:
        quantum = Decimal("0.000001")
        per_branch = (total_budget_usd / count).quantize(quantum)
    else:
        per_branch = per_branch_budget_usd

    allocated_total = per_branch * count
    if allocated_total > total_budget_usd:
        raise BranchBudgetExceededError(
            f"Requested total budget {allocated_total} exceeds cap {total_budget_usd}"
        )

    branches: list[BranchSpec] = []
    for idx in range(count):
        label = labels[idx] if labels is not None else f"branch-{idx + 1}"
        branches.append(
            BranchSpec(
                branch_id=new_ulid(),
                task_id=checkpoint.task_id,
                parent_id=parent_id,
                snapshot_id=checkpoint.snapshot_id,
                state=BranchState.pending,
                budget_usd=per_branch,
                spent_usd=Decimal("0.000000"),
                score=0.0,
                max_steps=max_steps,
                label=label,
            )
        )
    return branches
