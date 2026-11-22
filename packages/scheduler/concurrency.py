"""Overlap concurrency guard for active scheduled runs.

Callers: SchedulerRunner and unit tests.
Constraints: Prevents overlapping runs beyond schedule.max_concurrent.
"""

from __future__ import annotations


class ConcurrencyGuard:
    """Tracks active run counts per schedule_id to enforce max_concurrent."""

    def __init__(self) -> None:
        self._active: dict[str, int] = {}

    def active_count(self, schedule_id: str) -> int:
        """Return currently active run count for schedule_id."""
        return self._active.get(schedule_id, 0)

    def can_start(self, schedule_id: str, *, max_concurrent: int = 1) -> bool:
        """Return True if starting a run would not exceed max_concurrent."""
        return self.active_count(schedule_id) < max(1, max_concurrent)

    def acquire(self, schedule_id: str, *, max_concurrent: int = 1) -> bool:
        """Attempt to increment active count; return False if at capacity."""
        if not self.can_start(schedule_id, max_concurrent=max_concurrent):
            return False
        self._active[schedule_id] = self.active_count(schedule_id) + 1
        return True

    def release(self, schedule_id: str) -> None:
        """Decrement active count for schedule_id safely."""
        cur = self._active.get(schedule_id, 0)
        if cur <= 1:
            self._active.pop(schedule_id, None)
        else:
            self._active[schedule_id] = cur - 1


__all__ = ["ConcurrencyGuard"]
