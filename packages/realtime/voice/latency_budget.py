"""Per-stage voice latency budget tracking (STT, LLM, TTS, E2E) with p50/p95 stats."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

LatencyStage = Literal["stt", "llm", "tts", "e2e"]

DEFAULT_BUDGETS_MS: dict[LatencyStage, float] = {
    "stt": 250.0,
    "llm": 600.0,
    "tts": 250.0,
    "e2e": 1100.0,
}


@dataclass(frozen=True, slots=True)
class StageStats:
    """Aggregated latency percentiles and budget breach count for a stage."""

    count: int
    p50_ms: float
    p95_ms: float
    budget_ms: float
    budget_exceeded_count: int


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = max(0, min(len(sorted_vals) - 1, math.ceil(pct * len(sorted_vals)) - 1))
    return round(sorted_vals[idx], 2)


class LatencyBudgetTracker:
    """Tracks per-stage latencies and detects budget overruns."""

    def __init__(self, budgets_ms: dict[LatencyStage, float] | None = None) -> None:
        self._budgets: dict[LatencyStage, float] = dict(DEFAULT_BUDGETS_MS)
        if budgets_ms:
            self._budgets.update(budgets_ms)
        self._samples: dict[LatencyStage, list[float]] = {
            "stt": [],
            "llm": [],
            "tts": [],
            "e2e": [],
        }
        self.warnings: list[str] = []

    def record(self, stage: LatencyStage, duration_ms: float) -> bool:
        """Record a latency measurement in ms; returns True if within budget."""
        val = max(0.0, float(duration_ms))
        self._samples[stage].append(val)
        budget = self._budgets[stage]
        if val > budget:
            self.warnings.append(
                f"Latency budget exceeded for {stage}: {val:.1f}ms > {budget:.1f}ms"
            )
            return False
        return True

    def stats(self, stage: LatencyStage) -> StageStats:
        """Compute p50, p95, and overrun count for a given stage."""
        vals = sorted(self._samples[stage])
        budget = self._budgets[stage]
        exceeded = sum(1 for v in vals if v > budget)
        return StageStats(
            count=len(vals),
            p50_ms=_percentile(vals, 0.50),
            p95_ms=_percentile(vals, 0.95),
            budget_ms=budget,
            budget_exceeded_count=exceeded,
        )

    def report(self) -> dict[LatencyStage, StageStats]:
        """Return stats across all tracked stages."""
        return {stage: self.stats(stage) for stage in ("stt", "llm", "tts", "e2e")}
