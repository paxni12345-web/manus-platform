"""Calibration and bias auditing for LLM judges against human-scored sets."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CalibrationSample:
    """Paired human vs. judge score for one calibration item."""

    sample_id: str
    human_score: float
    judge_score: float
    group: str = "default"


@dataclass(frozen=True, slots=True)
class CalibrationReport:
    """Statistical calibration and bias report."""

    count: int
    mae: float
    rmse: float
    bias: float
    pearson_r: float
    is_biased: bool
    group_bias: dict[str, float]


def _pearson(xs: Sequence[float], ys: Sequence[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
    den_x = math.sqrt(sum((x - mean_x) ** 2 for x in xs))
    den_y = math.sqrt(sum((y - mean_y) ** 2 for y in ys))
    if den_x == 0.0 or den_y == 0.0:
        return 0.0
    return round(num / (den_x * den_y), 6)


def calibrate_judge(
    samples: Sequence[CalibrationSample],
    *,
    bias_threshold: float = 0.1,
) -> CalibrationReport:
    """Compute MAE, RMSE, signed bias, correlation, and per-group bias."""
    if not samples:
        raise ValueError("Calibration requires at least one sample")
    diffs = [s.judge_score - s.human_score for s in samples]
    n = len(samples)
    mae = round(sum(abs(d) for d in diffs) / n, 6)
    rmse = round(math.sqrt(sum(d * d for d in diffs) / n), 6)
    bias = round(sum(diffs) / n, 6)
    pearson_r = _pearson(
        [s.human_score for s in samples],
        [s.judge_score for s in samples],
    )
    grouped: dict[str, list[float]] = defaultdict(list)
    for sample, diff in zip(samples, diffs, strict=True):
        grouped[sample.group].append(diff)
    group_bias = {
        grp: round(sum(vals) / len(vals), 6) for grp, vals in sorted(grouped.items())
    }
    is_biased = abs(bias) > bias_threshold or any(
        abs(gb) > bias_threshold for gb in group_bias.values()
    )
    return CalibrationReport(
        count=n,
        mae=mae,
        rmse=rmse,
        bias=bias,
        pearson_r=pearson_r,
        is_biased=is_biased,
        group_bias=group_bias,
    )


def apply_bias_correction(score: float, report: CalibrationReport) -> float:
    """Subtract global judge bias and clamp to [0.0, 1.0]."""
    return round(max(0.0, min(1.0, score - report.bias)), 6)
