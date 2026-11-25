"""Background worker for parallel forked branch execution under a budget ceiling.

Callers: apps.worker.main and worker unit tests.
Constraints: Failure in one branch must never abort or fail sibling branches.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.sandbox_ext2 import BranchSpec, BranchState


@dataclass(frozen=True, slots=True)
class BranchOutcome:
    """Result returned by a single branch execution callable."""

    branch_id: str
    score: float
    spent_usd: Decimal = Decimal("0.000000")
    error: str | None = None


BranchRunner = Callable[[BranchSpec], Awaitable[BranchOutcome]]


@dataclass(slots=True)
class BranchWorker:
    """Executes forked branches concurrently with isolation and budget enforcement."""

    runner: BranchRunner
    max_concurrency: int = 4
    _results: dict[str, BranchSpec] = field(default_factory=dict)

    async def run_branches(
        self,
        branches: Sequence[BranchSpec],
        *,
        total_budget_usd: Decimal,
    ) -> list[BranchSpec]:
        """Run branches in parallel; isolate per-branch errors and rank by score."""
        planned_total = sum((b.budget_usd for b in branches), Decimal("0"))
        if planned_total > total_budget_usd:
            raise AppError(
                ErrorCode.QUOTA_EXCEEDED,
                "Combined branch budgets exceed total_budget_usd ceiling.",
            )

        semaphore = asyncio.Semaphore(max(1, self.max_concurrency))

        async def _run_one(spec: BranchSpec) -> BranchSpec:
            async with semaphore:
                try:
                    outcome = await self.runner(spec)
                except Exception as exc:  # noqa: BLE001
                    return spec.model_copy(
                        update={
                            "state": BranchState.failed,
                            "score": 0.0,
                            "label": spec.label or str(exc)[:120],
                        }
                    )

                if outcome.error is not None or outcome.spent_usd > spec.budget_usd:
                    return spec.model_copy(
                        update={
                            "state": BranchState.failed,
                            "spent_usd": outcome.spent_usd,
                            "score": 0.0,
                        }
                    )
                return spec.model_copy(
                    update={
                        "state": BranchState.completed,
                        "spent_usd": outcome.spent_usd,
                        "score": max(0.0, min(1.0, outcome.score)),
                    }
                )

        finished = await asyncio.gather(*(_run_one(b) for b in branches))
        for item in finished:
            self._results[item.branch_id] = item

        return sorted(
            finished,
            key=lambda b: (b.state == BranchState.completed, b.score),
            reverse=True,
        )


__all__ = ["BranchOutcome", "BranchRunner", "BranchWorker"]
