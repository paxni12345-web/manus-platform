"""Merge winning branch files/state back into main workspace and discard others."""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.sandbox_ext2 import BranchState
from packages.sandbox.ext2.branching.branch_manager import BranchManager


@dataclass(frozen=True, slots=True)
class MergeResult:
    """Result of merging a winning branch back into the main task state."""

    selected_branch_id: str
    discarded_branch_ids: tuple[str, ...]
    merged_files: dict[str, bytes]


def merge_back(
    manager: BranchManager,
    task_id: str,
    selected_branch_id: str,
    main_files: dict[str, bytes],
) -> MergeResult:
    """Apply selected branch files onto ``main_files`` and discard all siblings."""
    winner = manager.get(selected_branch_id)
    if winner.spec.task_id != task_id:
        raise ValueError(
            f"Branch {selected_branch_id} belongs to {winner.spec.task_id}, "
            f"not {task_id}"
        )
    if winner.spec.state in {BranchState.cancelled, BranchState.discarded}:
        raise ValueError(f"Cannot merge branch in state {winner.spec.state}")

    winner.spec = winner.spec.model_copy(update={"state": BranchState.selected})
    merged = dict(main_files)
    merged.update(winner.files)

    discarded: list[str] = []
    for record in manager.list_by_task(task_id):
        bid = record.spec.branch_id
        if bid == selected_branch_id:
            continue
        record.spec = record.spec.model_copy(update={"state": BranchState.discarded})
        record.files.clear()
        discarded.append(bid)

    return MergeResult(
        selected_branch_id=selected_branch_id,
        discarded_branch_ids=tuple(discarded),
        merged_files=merged,
    )
