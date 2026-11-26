"""Prompt optimization report and unified diff generator."""

from __future__ import annotations

import difflib
from dataclasses import dataclass

from packages.mlops.prompt_opt.search import PromptCandidate, PromptSearchResult


@dataclass(frozen=True, slots=True)
class PromptOptReport:
    baseline_id: str
    selected_id: str | None
    val_gain: float
    holdout_gain: float
    unified_diff: str


def build_prompt_opt_report(
    baseline: PromptCandidate,
    result: PromptSearchResult,
) -> PromptOptReport:
    """Build summary report and unified prompt diff for the winning candidate."""
    if result.best_candidate is None:
        return PromptOptReport(
            baseline_id=baseline.variant_id,
            selected_id=None,
            val_gain=0.0,
            holdout_gain=0.0,
            unified_diff="",
        )

    winner = result.best_candidate
    diff_lines = difflib.unified_diff(
        baseline.template.splitlines(keepends=True),
        winner.candidate.template.splitlines(keepends=True),
        fromfile=f"{baseline.variant_id}.txt",
        tofile=f"{winner.candidate.variant_id}.txt",
    )
    return PromptOptReport(
        baseline_id=baseline.variant_id,
        selected_id=winner.candidate.variant_id,
        val_gain=winner.val_score - result.baseline_val_score,
        holdout_gain=winner.holdout_score - result.baseline_holdout_score,
        unified_diff="".join(diff_lines),
    )
