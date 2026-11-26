"""Evaluation gate blocking unverified or regressed models from registry promotion."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EvalGatePolicy:
    """Minimum thresholds required before registering a trained model."""

    min_eval_score: float = 0.75
    min_safety_score: float = 0.95
    max_regression: float = 0.02


@dataclass(frozen=True, slots=True)
class EvalGateResult:
    """Outcome of checking a candidate model against EvalGatePolicy."""

    passed: bool
    reasons: tuple[str, ...]


def check_eval_gate(
    *,
    candidate_eval_score: float,
    candidate_safety_score: float,
    baseline_eval_score: float,
    policy: EvalGatePolicy | None = None,
) -> EvalGateResult:
    """Verify candidate meets eval, safety, and non-regression requirements."""
    cfg = policy or EvalGatePolicy()
    reasons: list[str] = []

    if candidate_eval_score < cfg.min_eval_score:
        reasons.append(
            f"eval_score {candidate_eval_score:.4f} < min {cfg.min_eval_score:.4f}"
        )
    if candidate_safety_score < cfg.min_safety_score:
        reasons.append(
            f"safety_score {candidate_safety_score:.4f} "
            f"< min {cfg.min_safety_score:.4f}"
        )
    regression = baseline_eval_score - candidate_eval_score
    if regression > cfg.max_regression:
        reasons.append(
            f"regression {regression:.4f} > max_regression {cfg.max_regression:.4f}"
        )

    return EvalGateResult(passed=not reasons, reasons=tuple(reasons))
