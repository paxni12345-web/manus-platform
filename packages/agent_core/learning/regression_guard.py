"""Eval regression guard: block prompt/model rollout when eval scores drop.

Callers: agent_core/learning/__init__.py.
Constraints: Compares candidate vs baseline eval score against max_drop threshold.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RegressionCheckResult:
    """Outcome of comparing candidate eval score against baseline."""

    allowed: bool
    delta: float
    reason: str = ""


def check_eval_regression(
    baseline_score: float,
    candidate_score: float,
    *,
    max_drop: float = 0.03,
) -> RegressionCheckResult:
    """Block rollout if candidate_score drops more than max_drop below baseline."""
    if max_drop < 0:
        raise ValueError("max_drop must be non-negative")
    delta = round(candidate_score - baseline_score, 6)
    if delta < -max_drop:
        return RegressionCheckResult(
            allowed=False,
            delta=delta,
            reason=(f"Eval score regressed by {-delta:.4f} (max drop {max_drop:.4f})."),
        )
    return RegressionCheckResult(allowed=True, delta=delta)
