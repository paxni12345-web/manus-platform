"""Detect flaky evaluation tasks by running a suite N times.

Callers: Developer/CI CLI, unit tests.
Constraints: Pure Pydantic + stdlib; <130 LOC; offline-safe.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from evals.runner import EvalMode, EvalRunner, TaskExecutor


class TaskFlakiness(BaseModel):
    """Stability metrics for a single task across N repeated runs."""

    task_id: str
    runs: int
    passes: int
    pass_rate: float
    flaky: bool


class FlakyDetectionReport(BaseModel):
    """Aggregated flakiness report across all tasks in a suite."""

    runs_per_task: int
    total_tasks: int
    flaky_tasks: list[str] = Field(default_factory=list)
    tasks: list[TaskFlakiness] = Field(default_factory=list)


async def detect_flaky_tasks(
    *,
    runs: int = 3,
    suite: str = "all",
    mode: EvalMode = "mock",
    config_path: Path = Path("evals/config.yaml"),
    tasks_dir: Path = Path("evals/tasks"),
    repo_root: Path | None = None,
    executor: TaskExecutor | None = None,
) -> FlakyDetectionReport:
    """Execute a suite `runs` times and flag any task with 0 < pass_rate < 1."""
    if runs < 1:
        raise ValueError("runs must be >= 1")
    runner = EvalRunner(
        config_path=config_path,
        tasks_dir=tasks_dir,
        repo_root=repo_root,
        executor=executor,
    )
    pass_counts: dict[str, int] = {}
    order: list[str] = []

    for _ in range(runs):
        rep = await runner.run_suite(mode=mode, suite=suite)
        for res in rep.results:
            if res.task_id not in pass_counts:
                pass_counts[res.task_id] = 0
                order.append(res.task_id)
            if res.passed:
                pass_counts[res.task_id] += 1

    items: list[TaskFlakiness] = []
    flaky_ids: list[str] = []
    for tid in order:
        p = pass_counts[tid]
        rate = round(p / runs, 4)
        is_flaky = 0 < p < runs
        if is_flaky:
            flaky_ids.append(tid)
        items.append(
            TaskFlakiness(
                task_id=tid, runs=runs, passes=p, pass_rate=rate, flaky=is_flaky
            )
        )
    return FlakyDetectionReport(
        runs_per_task=runs,
        total_tasks=len(items),
        flaky_tasks=flaky_ids,
        tasks=items,
    )
