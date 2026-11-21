"""Per-task skill invocation counter for UI telemetry and evaluation grading.

Callers: packages/skills/read_skill/tool.py and evals/runner.py.
Constraints: Pure in-memory counter; <= 280 LOC.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field


@dataclass(slots=True)
class SkillUsageTracker:
    """Tracks how many times each skill is read or invoked per task."""

    _counts: dict[str, dict[str, int]] = field(
        default_factory=lambda: defaultdict(lambda: defaultdict(int))
    )

    def record(self, task_id: str, skill_name: str) -> int:
        """Increment usage count for (task_id, skill_name) and return new count."""
        self._counts[task_id][skill_name] += 1
        return self._counts[task_id][skill_name]

    def get_task_usage(self, task_id: str) -> dict[str, int]:
        """Return mapping of skill_name -> invocation count for task_id."""
        return dict(self._counts.get(task_id, {}))


__all__ = ["SkillUsageTracker"]
