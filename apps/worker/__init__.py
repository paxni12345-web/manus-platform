"""Worker runtime package providing queue, lock, event bus, and metrics primitives.

Callers: apps.worker.runner, worker entrypoints, tests.
Constraints: Package re-export barrel without heavy import side effects.
"""

from apps.worker.event_bus import (
    WorkerEventBus,
    task_cancel_channel,
    task_events_channel,
)
from apps.worker.metrics import WorkerMetrics
from apps.worker.task_lock import (
    DEFAULT_LEASE_TTL_SECONDS,
    DEFAULT_LOCK_PREFIX,
    TaskLease,
    TaskLockManager,
)

__all__ = [
    "DEFAULT_LEASE_TTL_SECONDS",
    "DEFAULT_LOCK_PREFIX",
    "TaskLease",
    "TaskLockManager",
    "WorkerEventBus",
    "WorkerMetrics",
    "task_cancel_channel",
    "task_events_channel",
]
