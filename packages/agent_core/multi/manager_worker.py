"""Manager-worker coordination pattern with partial-failure tolerance."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class WorkerAssignment:
    """Unit of work assigned by a manager to a worker."""

    worker_id: str
    payload: Any


@dataclass(frozen=True, slots=True)
class WorkerResult:
    """Outcome reported by a single worker."""

    worker_id: str
    succeeded: bool
    output: Any = None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class ManagerSummary:
    """Aggregated manager outcome across succeeded and failed workers."""

    completed: list[WorkerResult]
    failed: list[WorkerResult]
    review_note: str


class ManagerWorkerCoordinator:
    """Dispatches assignments to workers, collects results, and reviews."""

    async def execute(
        self,
        *,
        assignments: Sequence[WorkerAssignment],
        worker_fn: Callable[[WorkerAssignment], Awaitable[Any]],
        reviewer_fn: Callable[[list[WorkerResult], list[WorkerResult]], str]
        | None = None,
    ) -> ManagerSummary:
        """Run all worker assignments concurrently; continue if some fail."""

        async def _run_one(item: WorkerAssignment) -> WorkerResult:
            try:
                output = await worker_fn(item)
                return WorkerResult(
                    worker_id=item.worker_id, succeeded=True, output=output
                )
            except Exception as exc:  # noqa: BLE001
                return WorkerResult(
                    worker_id=item.worker_id,
                    succeeded=False,
                    error=str(exc) or type(exc).__name__,
                )

        outcomes = await asyncio.gather(*(_run_one(item) for item in assignments))
        completed = [res for res in outcomes if res.succeeded]
        failed = [res for res in outcomes if not res.succeeded]
        note = (
            reviewer_fn(completed, failed)
            if reviewer_fn is not None
            else f"{len(completed)}/{len(outcomes)} worker(s) succeeded."
        )
        return ManagerSummary(completed=completed, failed=failed, review_note=note)


__all__ = [
    "ManagerSummary",
    "ManagerWorkerCoordinator",
    "WorkerAssignment",
    "WorkerResult",
]
