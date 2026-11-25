"""Branch lifecycle manager tracking states, results, and isolated cancellation."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from packages.contracts.common import Money
from packages.contracts.sandbox_ext2 import BranchSpec, BranchState


@dataclass(slots=True)
class BranchRecord:
    """Mutable runtime record for a single execution branch."""

    spec: BranchSpec
    files: dict[str, bytes] = field(default_factory=dict)
    output_summary: str = ""
    verifier_passed: bool = False


class BranchManager:
    """Track forked branches, their budgets, outputs, and isolated cancellation."""

    def __init__(self) -> None:
        self._branches: dict[str, BranchRecord] = {}

    def register(
        self,
        spec: BranchSpec,
        *,
        initial_files: dict[str, bytes] | None = None,
    ) -> BranchRecord:
        """Register a forked branch specification."""
        record = BranchRecord(
            spec=spec.model_copy(deep=True),
            files=dict(initial_files or {}),
        )
        self._branches[spec.branch_id] = record
        return record

    def get(self, branch_id: str) -> BranchRecord:
        """Return branch record or raise KeyError."""
        record = self._branches.get(branch_id)
        if record is None:
            raise KeyError(f"Unknown branch_id: {branch_id}")
        return record

    def start(self, branch_id: str) -> BranchSpec:
        """Transition a pending branch to running."""
        rec = self.get(branch_id)
        if rec.spec.state is not BranchState.pending:
            raise ValueError(f"Cannot start branch in state {rec.spec.state}")
        rec.spec = rec.spec.model_copy(update={"state": BranchState.running})
        return rec.spec

    def complete(
        self,
        branch_id: str,
        *,
        score: float,
        verifier_passed: bool,
        spent_usd: Money,
        files: dict[str, bytes] | None = None,
        output_summary: str = "",
    ) -> BranchSpec:
        """Mark a branch completed with score, spend, and produced files."""
        rec = self.get(branch_id)
        if rec.spec.state in {BranchState.cancelled, BranchState.discarded}:
            raise ValueError(f"Cannot complete branch in state {rec.spec.state}")
        if files is not None:
            rec.files = dict(files)
        rec.output_summary = output_summary
        rec.verifier_passed = verifier_passed
        rec.spec = rec.spec.model_copy(
            update={
                "state": BranchState.completed,
                "score": score,
                "spent_usd": spent_usd,
            }
        )
        return rec.spec

    def fail(
        self,
        branch_id: str,
        *,
        spent_usd: Money | None = None,
        reason: str = "",
    ) -> BranchSpec:
        """Mark a branch failed."""
        rec = self.get(branch_id)
        rec.output_summary = reason
        rec.verifier_passed = False
        new_spent = rec.spec.spent_usd if spent_usd is None else spent_usd
        rec.spec = rec.spec.model_copy(
            update={"state": BranchState.failed, "spent_usd": new_spent}
        )
        return rec.spec

    def cancel(self, branch_id: str, *, spent_usd: Money | None = None) -> BranchSpec:
        """Cancel a single branch without affecting any sibling branches."""
        rec = self.get(branch_id)
        if rec.spec.state in {BranchState.selected, BranchState.discarded}:
            return rec.spec
        new_spent = rec.spec.spent_usd if spent_usd is None else spent_usd
        rec.spec = rec.spec.model_copy(
            update={"state": BranchState.cancelled, "spent_usd": new_spent}
        )
        return rec.spec

    def list_by_task(self, task_id: str) -> list[BranchRecord]:
        """List all branch records belonging to a task."""
        return [r for r in self._branches.values() if r.spec.task_id == task_id]

    def total_spent(self, task_id: str) -> Money:
        """Sum spent_usd across all branches of a task."""
        return sum(
            (r.spec.spent_usd for r in self.list_by_task(task_id)),
            Decimal("0.000000"),
        )
