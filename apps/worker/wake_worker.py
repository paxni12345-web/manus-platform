"""Wake worker resuming sleeping long-horizon tasks when wake_at <= now.

Callers: apps/worker/main.py and unit tests.
Constraints: Uses async callbacks for due-task lookup & enqueue; <100 LOC.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass
class WakeWorker:
    """Polls sleeping tasks due for wakeup and re-enqueues them."""

    fetch_due_fn: Callable[[datetime], Awaitable[list[dict[str, Any]]]]
    enqueue_fn: Callable[[dict[str, Any]], Awaitable[None]]
    _now: Callable[[], datetime] = field(default=lambda: datetime.now(UTC))
    woken_ids: list[str] = field(default_factory=list)

    async def poll_once(self) -> int:
        """Fetch due sleeping tasks and enqueue each for execution."""
        due = await self.fetch_due_fn(self._now())
        for item in due:
            await self.enqueue_fn(item)
            tid = str(item.get("task_id", ""))
            if tid:
                self.woken_ids.append(tid)
        return len(due)
