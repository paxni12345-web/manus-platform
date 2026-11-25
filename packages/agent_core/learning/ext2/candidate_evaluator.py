"""A/B evaluation gate for proposed skills, playbooks, and lessons.

Callers: learning_worker, user_review_queue.
Constraints: Candidate must strictly beat baseline (eval_delta > min_delta); <= 300 LOC.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class EvalComparison(BaseModel):
    """Result of comparing a learning candidate against baseline on eval tasks."""

    model_config = ConfigDict(extra="forbid")

    baseline_score: float = Field(ge=0.0, le=1.0)
    candidate_score: float = Field(ge=0.0, le=1.0)
    eval_delta: float = Field(ge=-1.0, le=1.0)
    passed: bool
    reason: str


def evaluate_candidate(
    *,
    baseline_scores: list[float],
    candidate_scores: list[float],
    min_delta: float = 0.0,
) -> EvalComparison:
    """Compare candidate vs baseline scores; pass only when strictly better."""
    if not baseline_scores or len(baseline_scores) != len(candidate_scores):
        return EvalComparison(
            baseline_score=0.0,
            candidate_score=0.0,
            eval_delta=0.0,
            passed=False,
            reason="Evaluation sets must be non-empty and equal length",
        )

    base_avg = sum(baseline_scores) / len(baseline_scores)
    cand_avg = sum(candidate_scores) / len(candidate_scores)
    delta = round(cand_avg - base_avg, 6)
    passed = delta > min_delta
    reason = (
        f"Candidate improved eval by +{delta:.4f}"
        if passed
        else f"Candidate did not beat baseline (delta={delta:.4f})"
    )
    return EvalComparison(
        baseline_score=round(base_avg, 6),
        candidate_score=round(cand_avg, 6),
        eval_delta=delta,
        passed=passed,
        reason=reason,
    )


__all__ = ["EvalComparison", "evaluate_candidate"]
