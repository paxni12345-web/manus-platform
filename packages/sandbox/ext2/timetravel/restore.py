"""Non-destructive snapshot restore creating a new continuation branch."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from packages.contracts.common import Money, new_ulid
from packages.contracts.sandbox_ext2 import BranchSpec, BranchState, TimelineEntry
from packages.sandbox.ext2.snapshots.incremental import IncrementalSnapshotManager
from packages.sandbox.ext2.timetravel.timeline import TaskTimeline


@dataclass(frozen=True, slots=True)
class RestoreResult:
    """Result of restoring to a historical step without mutating history."""

    restored_entry: TimelineEntry
    new_branch: BranchSpec
    files: dict[str, bytes]


def restore_to_step(
    timeline: TaskTimeline,
    snapshots: IncrementalSnapshotManager,
    step_seq: int,
    *,
    budget_usd: Money = Decimal("0.500000"),
    label: str | None = None,
) -> RestoreResult:
    """Restore files at ``step_seq`` into a new branch while preserving history."""
    entry = timeline.get_step(step_seq)
    if entry is None:
        raise KeyError(f"No snapshot recorded for step_seq={step_seq}")

    files = snapshots.read_files(entry.snapshot_id)
    new_branch = BranchSpec(
        branch_id=new_ulid(),
        task_id=timeline.task_id,
        parent_id=entry.branch_id,
        snapshot_id=entry.snapshot_id,
        state=BranchState.pending,
        budget_usd=budget_usd,
        label=label or f"restore-step-{step_seq}",
    )
    return RestoreResult(
        restored_entry=entry,
        new_branch=new_branch,
        files=files,
    )
