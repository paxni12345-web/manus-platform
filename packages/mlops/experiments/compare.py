"""Comparison utility for experiment runs across parameters and metrics."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from packages.contracts.mlops import ExperimentRun


@dataclass(frozen=True, slots=True)
class RunComparison:
    baseline_id: str
    candidate_id: str
    param_diffs: dict[str, tuple[Any, Any]]
    metric_deltas: dict[str, float]


def compare_runs(baseline: ExperimentRun, candidate: ExperimentRun) -> RunComparison:
    """Compare parameters and metrics between two ExperimentRun records."""
    all_param_keys = sorted(set(baseline.params) | set(candidate.params))
    param_diffs: dict[str, tuple[Any, Any]] = {}
    for key in all_param_keys:
        b_val = baseline.params.get(key)
        c_val = candidate.params.get(key)
        if b_val != c_val:
            param_diffs[key] = (b_val, c_val)

    all_metric_keys = sorted(set(baseline.metrics) | set(candidate.metrics))
    metric_deltas: dict[str, float] = {}
    for key in all_metric_keys:
        b_num = baseline.metrics.get(key, 0.0)
        c_num = candidate.metrics.get(key, 0.0)
        metric_deltas[key] = c_num - b_num

    return RunComparison(
        baseline_id=baseline.id,
        candidate_id=candidate.id,
        param_diffs=param_diffs,
        metric_deltas=metric_deltas,
    )
