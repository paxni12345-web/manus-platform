"""Unit tests for prompt search holdout verification against val overfitting."""

from __future__ import annotations

from packages.mlops.prompt_opt.search import PromptCandidate, PromptSearchRunner


def test_search_rejects_candidate_that_overfits_validation_set() -> None:
    runner = PromptSearchRunner(max_overfit_gap=0.05)
    baseline = PromptCandidate(variant_id="base", template="Solve carefully.")
    overfitter = PromptCandidate(
        variant_id="overfit", template="Memorize val examples."
    )
    generalizer = PromptCandidate(variant_id="gen", template="Reason step by step.")

    scores: dict[tuple[str, str], float] = {
        ("base", "val"): 0.70,
        ("base", "holdout"): 0.70,
        ("overfit", "val"): 0.96,
        ("overfit", "holdout"): 0.65,
        ("gen", "val"): 0.82,
        ("gen", "holdout"): 0.80,
    }

    val_ids = ("v1", "v2")
    holdout_ids = ("h1", "h2")

    def eval_fn(cand: PromptCandidate, split: tuple[str, ...]) -> float:
        key = "val" if split == val_ids else "holdout"
        return scores[(cand.variant_id, key)]

    result = runner.search(
        baseline, [overfitter, generalizer], val_ids, holdout_ids, eval_fn
    )

    assert result.best_candidate is not None
    assert result.best_candidate.candidate.variant_id == "gen"
    overfit_eval = next(
        e for e in result.all_evaluations if e.candidate.variant_id == "overfit"
    )
    assert overfit_eval.accepted is False
    assert overfit_eval.overfit_gap > 0.05
