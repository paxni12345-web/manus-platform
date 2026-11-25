"""Usage and feedback aggregation tracker for installed skills.

Callers: Skill telemetry, lifecycle manager, and analytics endpoints.
Constraints: Pure Python; <= 300 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SkillUsageEvent:
    """Single recorded invocation and optional user rating for a skill."""

    skill_name: str
    success: bool
    latency_ms: int = 0
    rating: float | None = None


@dataclass(frozen=True, slots=True)
class SkillUsageSummary:
    """Aggregated usage metrics for one skill."""

    skill_name: str
    total_calls: int
    success_count: int
    failure_count: int
    success_rate: float
    avg_latency_ms: float
    avg_rating: float | None


class SkillUsageTracker:
    """In-memory aggregator for skill invocations and feedback ratings."""

    def __init__(self) -> None:
        self._events: dict[str, list[SkillUsageEvent]] = {}

    def record(self, event: SkillUsageEvent) -> None:
        """Record a skill usage event."""
        self._events.setdefault(event.skill_name, []).append(event)

    def summarize(self, skill_name: str) -> SkillUsageSummary:
        """Compute aggregated metrics for skill_name."""
        events = self._events.get(skill_name, [])
        total = len(events)
        if total == 0:
            return SkillUsageSummary(
                skill_name=skill_name,
                total_calls=0,
                success_count=0,
                failure_count=0,
                success_rate=0.0,
                avg_latency_ms=0.0,
                avg_rating=None,
            )
        success_count = sum(1 for e in events if e.success)
        failure_count = total - success_count
        avg_latency = sum(e.latency_ms for e in events) / total
        ratings = [e.rating for e in events if e.rating is not None]
        avg_rating = (sum(ratings) / len(ratings)) if ratings else None
        return SkillUsageSummary(
            skill_name=skill_name,
            total_calls=total,
            success_count=success_count,
            failure_count=failure_count,
            success_rate=success_count / total,
            avg_latency_ms=avg_latency,
            avg_rating=avg_rating,
        )

    def summarize_all(self) -> dict[str, SkillUsageSummary]:
        """Return summaries for all tracked skills."""
        return {name: self.summarize(name) for name in sorted(self._events)}


__all__ = ["SkillUsageEvent", "SkillUsageSummary", "SkillUsageTracker"]
