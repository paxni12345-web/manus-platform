"""Skill lifecycle state manager (active, deprecated, auto-disabled on low eval).

Callers: SkillRegistry sync, eval pipelines, and admin tools.
Constraints: Pure Python; <= 300 LOC.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum


class SkillLifecycleState(StrEnum):
    """Lifecycle status governing whether a skill can be invoked."""

    active = "active"
    deprecated = "deprecated"
    disabled = "disabled"


@dataclass(frozen=True, slots=True)
class LifecycleRecord:
    """Current lifecycle status and reason for a named skill."""

    name: str
    state: SkillLifecycleState
    reason: str = ""


class LifecycleManager:
    """Tracks deprecation/disablement flags and enforces eval score thresholds."""

    def __init__(self) -> None:
        self._records: dict[str, LifecycleRecord] = {}

    def set_state(
        self,
        name: str,
        state: SkillLifecycleState,
        *,
        reason: str = "",
    ) -> LifecycleRecord:
        """Explicitly set lifecycle state for a skill."""
        record = LifecycleRecord(name=name, state=state, reason=reason)
        self._records[name] = record
        return record

    def get(self, name: str) -> LifecycleRecord:
        """Return lifecycle record for name (defaults to active)."""
        return self._records.get(
            name, LifecycleRecord(name=name, state=SkillLifecycleState.active)
        )

    def is_active(self, name: str) -> bool:
        """Return True if the skill is neither deprecated nor disabled."""
        return self.get(name).state == SkillLifecycleState.active

    def evaluate_and_enforce(
        self,
        eval_scores: Mapping[str, float],
        *,
        min_score: float = 0.6,
    ) -> list[LifecycleRecord]:
        """Auto-disable any skill whose eval score falls below min_score."""
        changed: list[LifecycleRecord] = []
        for name, score in sorted(eval_scores.items()):
            if score < min_score:
                rec = self.set_state(
                    name,
                    SkillLifecycleState.disabled,
                    reason=f"eval score {score:.2f} below threshold {min_score:.2f}",
                )
                changed.append(rec)
        return changed


__all__ = ["LifecycleManager", "LifecycleRecord", "SkillLifecycleState"]
