"""Per-model, per-task-type quality scoreboard updated from evaluation runs.

Callers: routing_from_evals.py, thai_benchmarks.py, and unit tests.
Constraints: Pure in-memory aggregation; zero DB or upper-layer dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ModelScoreEntry:
    """Aggregated evaluation metrics for one (model_id, task_type) pair."""

    model_id: str
    task_type: str
    avg_score: float
    pass_rate: float
    avg_latency_ms: float
    sample_count: int


@dataclass(slots=True)
class _Accumulator:
    total_score: float = 0.0
    passed_count: int = 0
    total_latency_ms: float = 0.0
    sample_count: int = 0


class ModelScoreboard:
    """Stores and ranks per-task model quality metrics from eval results."""

    def __init__(self) -> None:
        self._stats: dict[tuple[str, str], _Accumulator] = {}

    def record_eval(
        self,
        *,
        model_id: str,
        task_type: str,
        score: float,
        passed: bool,
        latency_ms: float = 0.0,
    ) -> ModelScoreEntry:
        """Record a single evaluation outcome and return updated ModelScoreEntry."""
        if not 0.0 <= score <= 1.0:
            raise ValueError("score must be in [0.0, 1.0]")
        acc = self._stats.setdefault((model_id, task_type), _Accumulator())
        acc.total_score += score
        acc.passed_count += 1 if passed else 0
        acc.total_latency_ms += max(0.0, latency_ms)
        acc.sample_count += 1
        return self.get_entry(model_id, task_type)  # type: ignore[return-value]

    def get_entry(self, model_id: str, task_type: str) -> ModelScoreEntry | None:
        """Return ModelScoreEntry for (model_id, task_type), or None if unseen."""
        acc = self._stats.get((model_id, task_type))
        if acc is None or acc.sample_count == 0:
            return None
        n = acc.sample_count
        return ModelScoreEntry(
            model_id=model_id,
            task_type=task_type,
            avg_score=acc.total_score / n,
            pass_rate=acc.passed_count / n,
            avg_latency_ms=acc.total_latency_ms / n,
            sample_count=n,
        )

    def top_models(self, task_type: str) -> list[ModelScoreEntry]:
        """Return all evaluated models for task_type sorted best-first."""
        entries = [
            entry
            for (mid, ttype) in self._stats
            if ttype == task_type and (entry := self.get_entry(mid, ttype)) is not None
        ]
        entries.sort(
            key=lambda e: (-e.avg_score, -e.pass_rate, e.avg_latency_ms, e.model_id)
        )
        return entries


__all__ = ["ModelScoreEntry", "ModelScoreboard"]
