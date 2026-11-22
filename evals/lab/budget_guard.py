"""Per-run USD cost ceiling guard with partial-report support.

Callers: scripts/run_eval_matrix.py, evals runner, unit tests.
Constraints: Pure Pydantic + stdlib; halts cleanly before overspending.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class PartialBudgetReport(BaseModel):
    """Summary returned when an eval run finishes or halts on budget ceiling."""

    max_cost_usd: float
    spent_usd: float
    halted: bool
    halt_reason: str | None = None
    completed_tasks: int
    results: list[dict[str, Any]] = Field(default_factory=list)


class BudgetGuard:
    """Enforces a strict USD cost ceiling across an eval run."""

    def __init__(self, max_cost_usd: float) -> None:
        if max_cost_usd < 0.0:
            raise ValueError("max_cost_usd must be >= 0")
        self._max_cost_usd = max_cost_usd
        self._spent_usd = 0.0
        self._halted = False
        self._halt_reason: str | None = None
        self._results: list[dict[str, Any]] = []

    @property
    def spent_usd(self) -> float:
        """Total USD recorded so far."""
        return round(self._spent_usd, 6)

    @property
    def halted(self) -> bool:
        """True if the budget ceiling has been reached or exceeded."""
        return self._halted

    def can_continue(self, estimated_next_usd: float = 0.0) -> bool:
        """Return True if another task can run within the cost ceiling."""
        if self._halted:
            return False
        if self._spent_usd + estimated_next_usd > self._max_cost_usd:
            self._halted = True
            self._halt_reason = (
                f"Budget ceiling ${self._max_cost_usd:.4f} reached "
                f"(spent ${self._spent_usd:.4f}, next ${estimated_next_usd:.4f})"
            )
            return False
        return True

    def record_task(
        self,
        task_id: str,
        *,
        cost_usd: float,
        passed: bool,
        score: float,
    ) -> bool:
        """Record a completed task; return False if ceiling is now exceeded."""
        if cost_usd < 0.0:
            raise ValueError("cost_usd must be >= 0")
        if self._spent_usd + cost_usd > self._max_cost_usd:
            self._halted = True
            self._halt_reason = (
                f"Task {task_id} would exceed budget ceiling "
                f"${self._max_cost_usd:.4f} (spent ${self._spent_usd:.4f})"
            )
            return False
        self._spent_usd += cost_usd
        self._results.append(
            {
                "task_id": task_id,
                "cost_usd": cost_usd,
                "passed": passed,
                "score": score,
            }
        )
        return True

    def partial_report(self) -> PartialBudgetReport:
        """Return partial results collected prior to halt or completion."""
        return PartialBudgetReport(
            max_cost_usd=self._max_cost_usd,
            spent_usd=self.spent_usd,
            halted=self._halted,
            halt_reason=self._halt_reason,
            completed_tasks=len(self._results),
            results=list(self._results),
        )


__all__ = ["BudgetGuard", "PartialBudgetReport"]
