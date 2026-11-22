"""Auto-pause failure policy after N consecutive schedule failures.

Callers: SchedulerRunner and unit tests.
Constraints: Resets consecutive failure count on any success.
"""

from __future__ import annotations


class FailurePolicy:
    """Tracks consecutive failures per schedule and triggers auto-pause at threshold."""

    def __init__(self, *, max_consecutive_failures: int = 5) -> None:
        self._threshold = max(1, max_consecutive_failures)
        self._counts: dict[str, int] = {}

    def record_success(self, schedule_id: str) -> None:
        """Reset consecutive failure counter after a successful run."""
        self._counts.pop(schedule_id, None)

    def record_failure(self, schedule_id: str) -> bool:
        """Increment failure count; return True if schedule should be auto-paused."""
        count = self._counts.get(schedule_id, 0) + 1
        self._counts[schedule_id] = count
        return count >= self._threshold

    def consecutive_failures(self, schedule_id: str) -> int:
        """Return current consecutive failure count for schedule_id."""
        return self._counts.get(schedule_id, 0)


__all__ = ["FailurePolicy"]
