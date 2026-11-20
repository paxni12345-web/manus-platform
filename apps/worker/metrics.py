"""Worker operational metric hooks for queue lag, active tasks, and step latency.

Callers: apps.worker.runner, recovery, queue consumers.
Constraints: Bridges gracefully to packages.observability.metrics without hard import.
"""

from __future__ import annotations

import importlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from time import perf_counter
from typing import Any


def _load_obs_metrics() -> Any | None:
    try:
        return importlib.import_module("packages.observability.metrics")
    except Exception:
        return None


def _call_hook(
    module: Any | None, attr_names: tuple[str, ...], *args: Any, **kwargs: Any
) -> None:
    if module is None:
        return
    for name in attr_names:
        target = getattr(module, name, None)
        if target is None:
            continue
        if callable(target):
            target(*args, **kwargs)
            return
        labels = getattr(target, "labels", None)
        if callable(labels) and kwargs:
            labeled = labels(**kwargs)
            for method in ("inc", "dec", "set", "observe"):
                fn = getattr(labeled, method, None)
                if callable(fn):
                    fn(*args) if args else fn()
                    return


@dataclass(slots=True)
class WorkerMetrics:
    """Tracks worker queue lag, active task gauge, resume count, and step latency."""

    worker_id: str = "worker-1"
    active_tasks: int = 0
    pending_messages: int = 0
    queue_lag_seconds: float = 0.0
    resume_count: int = 0
    completed_tasks: int = 0
    failed_tasks: int = 0
    step_latencies: dict[str, list[float]] = field(default_factory=dict)

    def increment_active(self, delta: int = 1) -> int:
        """Adjust active task count upward and notify observability metrics."""
        self.active_tasks = max(0, self.active_tasks + delta)
        obs = _load_obs_metrics()
        _call_hook(obs, ("set_tasks_active", "tasks_active"), self.active_tasks)
        return self.active_tasks

    def decrement_active(self, delta: int = 1) -> int:
        """Adjust active task count downward and notify observability metrics."""
        self.active_tasks = max(0, self.active_tasks - delta)
        obs = _load_obs_metrics()
        _call_hook(obs, ("set_tasks_active", "tasks_active"), self.active_tasks)
        return self.active_tasks

    def record_queue_lag(
        self,
        *,
        enqueued_at: datetime | None = None,
        lag_seconds: float | None = None,
        pending_count: int | None = None,
    ) -> float:
        """Compute and record Redis stream queue lag and pending backlog count."""
        computed = lag_seconds
        if computed is None and enqueued_at is not None:
            now = datetime.now(UTC)
            ref = (
                enqueued_at
                if enqueued_at.tzinfo is not None
                else enqueued_at.replace(tzinfo=UTC)
            )
            computed = max(0.0, (now - ref).total_seconds())
        if computed is not None:
            self.queue_lag_seconds = max(0.0, float(computed))
        if pending_count is not None:
            self.pending_messages = max(0, int(pending_count))

        obs = _load_obs_metrics()
        _call_hook(
            obs,
            ("observe_queue_lag", "redis_stream_lag_seconds"),
            self.queue_lag_seconds,
        )
        if pending_count is not None:
            _call_hook(
                obs,
                ("set_pending_tasks", "redis_stream_pending_tasks"),
                self.pending_messages,
            )
        return self.queue_lag_seconds

    def record_resume(self, *, count: int = 1) -> int:
        """Increment resumed-task counter."""
        self.resume_count += max(1, count)
        obs = _load_obs_metrics()
        _call_hook(obs, ("inc_worker_resumes", "worker_resumes_total"), count)
        return self.resume_count

    def record_step_latency(self, tool_name: str, duration_seconds: float) -> None:
        """Record step execution duration seconds tagged by tool name."""
        bounded = max(0.0, float(duration_seconds))
        bucket = self.step_latencies.setdefault(tool_name, [])
        bucket.append(bounded)
        if len(bucket) > 256:
            del bucket[:-256]
        obs = _load_obs_metrics()
        _call_hook(
            obs, ("observe_step_duration", "step_duration"), bounded, tool=tool_name
        )

    def record_task_outcome(
        self, status: str, *, duration_seconds: float | None = None
    ) -> None:
        """Record terminal task count and optional duration."""
        if status == "completed":
            self.completed_tasks += 1
        elif status in {"failed", "timeout"}:
            self.failed_tasks += 1
        obs = _load_obs_metrics()
        _call_hook(obs, ("inc_tasks_total", "tasks_total"), 1, status=status)
        if duration_seconds is not None:
            _call_hook(
                obs,
                ("observe_task_duration", "task_duration"),
                max(0.0, float(duration_seconds)),
            )

    @asynccontextmanager
    async def track_task(
        self, *, enqueued_at: datetime | None = None
    ) -> AsyncIterator[None]:
        """Update queue lag on entry and active gauge across task lifetime."""
        if enqueued_at is not None:
            self.record_queue_lag(enqueued_at=enqueued_at)
        self.increment_active()
        try:
            yield
        finally:
            self.decrement_active()

    @asynccontextmanager
    async def measure_step(self, tool_name: str) -> AsyncIterator[None]:
        """Async context manager timing a single agent step execution."""
        started = perf_counter()
        try:
            yield
        finally:
            self.record_step_latency(tool_name, perf_counter() - started)

    def snapshot(self) -> dict[str, Any]:
        """Return JSON-serializable snapshot of current worker metrics."""
        return {
            "worker_id": self.worker_id,
            "active_tasks": self.active_tasks,
            "pending_messages": self.pending_messages,
            "queue_lag_seconds": round(self.queue_lag_seconds, 6),
            "resume_count": self.resume_count,
            "completed_tasks": self.completed_tasks,
            "failed_tasks": self.failed_tasks,
        }


__all__ = ["WorkerMetrics"]
