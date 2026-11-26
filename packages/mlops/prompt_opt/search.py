"""Prompt variant search with validation/holdout split to prevent overfitting."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PromptCandidate:
    variant_id: str
    template: str
    few_shot_examples: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class CandidateEvaluation:
    candidate: PromptCandidate
    val_score: float
    holdout_score: float
    overfit_gap: float
    accepted: bool


@dataclass(frozen=True, slots=True)
class PromptSearchResult:
    baseline_val_score: float
    baseline_holdout_score: float
    best_candidate: CandidateEvaluation | None
    all_evaluations: tuple[CandidateEvaluation, ...]


EvalSplitFn = Callable[[PromptCandidate, tuple[str, ...]], float]


class PromptSearchRunner:
    """Searches prompt candidates on validation set and gates on holdout."""

    def __init__(self, max_overfit_gap: float = 0.08) -> None:
        if max_overfit_gap < 0.0:
            raise ValueError("max_overfit_gap must be non-negative")
        self.max_overfit_gap = max_overfit_gap

    def search(
        self,
        baseline: PromptCandidate,
        candidates: list[PromptCandidate],
        val_ids: tuple[str, ...],
        holdout_ids: tuple[str, ...],
        eval_fn: EvalSplitFn,
    ) -> PromptSearchResult:
        if not val_ids or not holdout_ids:
            raise ValueError("Both val_ids and holdout_ids must be non-empty")
        if set(val_ids) & set(holdout_ids):
            raise ValueError("val_ids and holdout_ids must be disjoint")

        base_val = eval_fn(baseline, val_ids)
        base_holdout = eval_fn(baseline, holdout_ids)

        evals: list[CandidateEvaluation] = []
        accepted: list[CandidateEvaluation] = []

        for cand in candidates:
            val_score = eval_fn(cand, val_ids)
            holdout_score = eval_fn(cand, holdout_ids)
            gap = val_score - holdout_score
            is_accepted = (
                val_score > base_val
                and holdout_score >= base_holdout
                and gap <= self.max_overfit_gap
            )
            ev = CandidateEvaluation(
                candidate=cand,
                val_score=val_score,
                holdout_score=holdout_score,
                overfit_gap=gap,
                accepted=is_accepted,
            )
            evals.append(ev)
            if is_accepted:
                accepted.append(ev)

        best = max(accepted, key=lambda e: e.holdout_score) if accepted else None
        return PromptSearchResult(
            baseline_val_score=base_val,
            baseline_holdout_score=base_holdout,
            best_candidate=best,
            all_evaluations=tuple(evals),
        )
