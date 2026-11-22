"""Historical calibration for step cost multipliers and error reporting.

Callers: offline/periodic calibration job and unit tests.
Constraints: Strictly Decimal math; backtest error decreases after calibration.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

from packages.billing.costplan.step_estimator import StepKind

_QUANTUM: Final[Decimal] = Decimal("0.000001")


@dataclass(frozen=True, slots=True)
class CalibrationSample:
    """Observed pair of estimated vs actual cost for one historical step."""

    kind: StepKind
    estimated_usd: Decimal
    actual_usd: Decimal


@dataclass(frozen=True, slots=True)
class CalibrationReport:
    """Calibration output with updated multipliers and error metrics."""

    mae_before_usd: Decimal
    mae_after_usd: Decimal
    multipliers: dict[StepKind, Decimal]


def _compute_mae(
    samples: Sequence[CalibrationSample],
    multipliers: dict[StepKind, Decimal],
) -> Decimal:
    if not samples:
        return Decimal("0")
    total_err = Decimal("0")
    for s in samples:
        mult = multipliers.get(s.kind, Decimal("1"))
        adjusted = s.estimated_usd * mult
        total_err += abs(adjusted - s.actual_usd)
    return (total_err / Decimal(len(samples))).quantize(
        _QUANTUM, rounding=ROUND_HALF_UP
    )


def calibrate_multipliers(
    samples: Sequence[CalibrationSample],
    *,
    current_multipliers: dict[StepKind, Decimal] | None = None,
    learning_rate: Decimal = Decimal("1.0"),
) -> CalibrationReport:
    """Adjust per-StepKind multipliers from historical samples and report MAE."""
    base: dict[StepKind, Decimal] = dict(current_multipliers or {})
    mae_before = _compute_mae(samples, base)

    est_sums: dict[StepKind, Decimal] = defaultdict(Decimal)
    act_sums: dict[StepKind, Decimal] = defaultdict(Decimal)
    for s in samples:
        if s.estimated_usd > Decimal("0") and s.actual_usd >= Decimal("0"):
            est_sums[s.kind] += s.estimated_usd
            act_sums[s.kind] += s.actual_usd

    updated: dict[StepKind, Decimal] = dict(base)
    for kind, est_sum in est_sums.items():
        if est_sum > Decimal("0"):
            target_mult = act_sums[kind] / est_sum
            prev_mult = base.get(kind, Decimal("1"))
            new_mult = prev_mult + learning_rate * (target_mult - prev_mult)
            updated[kind] = max(
                Decimal("0.100000"),
                new_mult.quantize(_QUANTUM, rounding=ROUND_HALF_UP),
            )

    mae_after = _compute_mae(samples, updated)
    return CalibrationReport(
        mae_before_usd=mae_before,
        mae_after_usd=mae_after,
        multipliers=updated,
    )


__all__ = ["CalibrationReport", "CalibrationSample", "calibrate_multipliers"]
