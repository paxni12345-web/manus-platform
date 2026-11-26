"""Internal leaderboard ranking models, prompts, and versions."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class LeaderboardEntry:
    subject_id: str
    model: str
    prompt_version: str
    suite: str
    scores: dict[str, float] = field(default_factory=dict)
    cost_usd: float = 0.0
    latency_ms: float = 0.0


@dataclass(frozen=True, slots=True)
class RankedEntry:
    rank: int
    entry: LeaderboardEntry
    primary_score: float


class Leaderboard:
    """Ranks evaluation entries by a primary metric with cost/latency tie-breakers."""

    def __init__(self, primary_metric: str = "overall") -> None:
        self.primary_metric = primary_metric
        self._entries: list[LeaderboardEntry] = []

    def add_entry(self, entry: LeaderboardEntry) -> None:
        self._entries.append(entry)

    def rank(self, suite: str | None = None) -> list[RankedEntry]:
        filtered = [e for e in self._entries if suite is None or e.suite == suite]
        ordered = sorted(
            filtered,
            key=lambda e: (
                -e.scores.get(self.primary_metric, 0.0),
                e.cost_usd,
                e.latency_ms,
                e.subject_id,
            ),
        )
        return [
            RankedEntry(
                rank=idx + 1,
                entry=entry,
                primary_score=entry.scores.get(self.primary_metric, 0.0),
            )
            for idx, entry in enumerate(ordered)
        ]
