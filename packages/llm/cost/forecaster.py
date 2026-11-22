"""Pre-run task cost forecaster producing Decimal min-max ranges from history.

Callers: Task planner, budget estimator, and unit tests.
Constraints: Strictly Decimal arithmetic (no floats); uses task_kind + history.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

_USD_QUANTUM: Final[Decimal] = Decimal("0.000001")
_DEFAULT_MIN_USD: Final[Decimal] = Decimal("0.005000")
_DEFAULT_MAX_USD: Final[Decimal] = Decimal("0.250000")


@dataclass(frozen=True, slots=True)
class CostForecast:
    """Estimated pre-run Decimal USD cost range for a task."""

    task_kind: str
    min_usd: Decimal
    expected_usd: Decimal
    max_usd: Decimal
    sample_count: int


def _q(val: Decimal) -> Decimal:
    return val.quantize(_USD_QUANTUM, rounding=ROUND_HALF_UP)


class TaskCostForecaster:
    """Forecasts min/expected/max USD cost for a task kind using historical runs."""

    def __init__(
        self,
        *,
        default_min_usd: Decimal = _DEFAULT_MIN_USD,
        default_max_usd: Decimal = _DEFAULT_MAX_USD,
    ) -> None:
        self._default_min = default_min_usd
        self._default_max = default_max_usd
        self._history: dict[str, list[Decimal]] = {}

    def record_actual(self, task_kind: str, actual_usd: Decimal) -> None:
        """Record an observed task cost for future forecasting."""
        if actual_usd < Decimal("0"):
            raise ValueError("actual_usd must be non-negative")
        self._history.setdefault(task_kind, []).append(actual_usd)

    def seed_history(self, task_kind: str, samples: Sequence[Decimal]) -> None:
        """Seed multiple historical Decimal cost samples for task_kind."""
        for sample in samples:
            self.record_actual(task_kind, sample)

    def forecast(self, task_kind: str) -> CostForecast:
        """Produce min-max and expected Decimal USD forecast for task_kind."""
        samples = sorted(self._history.get(task_kind, []))
        if not samples:
            exp = _q((self._default_min + self._default_max) / Decimal("2"))
            return CostForecast(
                task_kind=task_kind,
                min_usd=_q(self._default_min),
                expected_usd=exp,
                max_usd=_q(self._default_max),
                sample_count=0,
            )

        n = len(samples)
        low_idx = max(0, (n - 1) // 10)
        high_idx = min(n - 1, ((n - 1) * 9 + 9) // 10)
        min_val = samples[low_idx]
        max_val = samples[high_idx]
        if n < 3:
            # Widen small-sample bounds slightly using Decimal multipliers
            min_val = _q(min_val * Decimal("0.80"))
            max_val = _q(max_val * Decimal("1.25"))
        avg_val = sum(samples, Decimal("0")) / Decimal(n)
        return CostForecast(
            task_kind=task_kind,
            min_usd=_q(min_val),
            expected_usd=_q(avg_val),
            max_usd=_q(max_val),
            sample_count=n,
        )


__all__ = ["CostForecast", "TaskCostForecaster"]
