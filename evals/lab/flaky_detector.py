"""Lab flaky-task detector and quarantine classifier.

Callers: CI pipelines, scripts/run_eval_matrix.py, unit tests.
Constraints: Pure Pydantic + stdlib; deterministic; offline-safe.
"""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable, Sequence

from pydantic import BaseModel, Field


class TaskStability(BaseModel):
    """Repeated-run stability metrics for a single task."""

    task_id: str
    runs: int
    passes: int
    pass_rate: float
    flaky: bool
    quarantined: bool


class FlakyDetectionSummary(BaseModel):
    """Aggregated stability report with quarantined task list."""

    runs_per_task: int
    total_tasks: int
    flaky_tasks: list[str] = Field(default_factory=list)
    quarantined_tasks: list[str] = Field(default_factory=list)
    tasks: list[TaskStability] = Field(default_factory=list)


TrialFn = Callable[[str, int], bool | Awaitable[bool]]


async def detect_flaky(
    task_ids: Sequence[str],
    trial_fn: TrialFn,
    *,
    runs: int = 3,
    quarantine: bool = True,
) -> FlakyDetectionSummary:
    """Run each task `runs` times; flag and optionally quarantine 0 < pass_rate < 1."""
    if runs < 1:
        raise ValueError("runs must be >= 1")

    items: list[TaskStability] = []
    flaky_ids: list[str] = []
    quarantined_ids: list[str] = []

    for task_id in task_ids:
        passes = 0
        for idx in range(runs):
            outcome = trial_fn(task_id, idx)
            if inspect.isawaitable(outcome):
                passed = bool(await outcome)
            else:
                passed = bool(outcome)
            if passed:
                passes += 1
        rate = round(passes / runs, 4)
        is_flaky = 0 < passes < runs
        is_quarantined = is_flaky and quarantine
        if is_flaky:
            flaky_ids.append(task_id)
        if is_quarantined:
            quarantined_ids.append(task_id)
        items.append(
            TaskStability(
                task_id=task_id,
                runs=runs,
                passes=passes,
                pass_rate=rate,
                flaky=is_flaky,
                quarantined=is_quarantined,
            )
        )

    return FlakyDetectionSummary(
        runs_per_task=runs,
        total_tasks=len(items),
        flaky_tasks=flaky_ids,
        quarantined_tasks=quarantined_ids,
        tasks=items,
    )


__all__ = ["FlakyDetectionSummary", "TaskStability", "TrialFn", "detect_flaky"]
