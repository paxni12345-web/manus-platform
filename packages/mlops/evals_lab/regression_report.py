"""Regression report comparing candidate metrics against baseline thresholds."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MetricDelta:
    metric: str
    baseline: float
    candidate: float
    delta: float
    regressed: bool


@dataclass(frozen=True, slots=True)
class RegressionReport:
    baseline_ref: str
    candidate_ref: str
    deltas: tuple[MetricDelta, ...]
    regressed_metrics: tuple[str, ...]
    passed: bool


def build_regression_report(
    baseline_ref: str,
    candidate_ref: str,
    baseline_metrics: dict[str, float],
    candidate_metrics: dict[str, float],
    *,
    max_allowed_drop: float = 0.02,
    lower_is_better: frozenset[str] = frozenset(),
) -> RegressionReport:
    """Compare candidate metrics to baseline and flag threshold regressions."""
    if max_allowed_drop < 0.0:
        raise ValueError("max_allowed_drop must be non-negative")

    deltas: list[MetricDelta] = []
    regressed_metrics: list[str] = []

    for metric in sorted(baseline_metrics):
        base_val = baseline_metrics[metric]
        cand_val = candidate_metrics.get(metric, base_val)
        delta = cand_val - base_val
        if metric in lower_is_better:
            is_regressed = (cand_val - base_val) > max_allowed_drop
        else:
            is_regressed = (base_val - cand_val) > max_allowed_drop
        if is_regressed:
            regressed_metrics.append(metric)
        deltas.append(
            MetricDelta(
                metric=metric,
                baseline=base_val,
                candidate=cand_val,
                delta=delta,
                regressed=is_regressed,
            )
        )

    return RegressionReport(
        baseline_ref=baseline_ref,
        candidate_ref=candidate_ref,
        deltas=tuple(deltas),
        regressed_metrics=tuple(regressed_metrics),
        passed=not regressed_metrics,
    )
