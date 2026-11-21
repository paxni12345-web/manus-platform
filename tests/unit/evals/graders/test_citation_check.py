"""Unit tests for evals/graders/citation_check.py."""

from __future__ import annotations

from pathlib import Path

from evals.grader_base import EvalTargetContext
from evals.graders.citation_check import CitationCheckGrader


async def test_citation_check_passes_and_catches_uncited(tmp_path: Path) -> None:
    """Requires citations and rejects uncited claims when require_per_claim=True."""
    grader = CitationCheckGrader()
    ctx_ok = EvalTargetContext(
        task_id="E032",
        workspace_dir=tmp_path,
        final_summary=(
            "Thai coffee market grew 8% [1]. Exports rose [source:handbook_th]."
        ),
    )
    res_ok = await grader.grade(ctx_ok, {"min_citations": 2})
    assert res_ok.passed is True

    ctx_bad = EvalTargetContext(
        task_id="E032",
        workspace_dir=tmp_path,
        final_summary="Coffee market grew 8% without any source.",
    )
    res_bad = await grader.grade(
        ctx_bad, {"min_citations": 1, "require_per_claim": True}
    )
    assert res_bad.passed is False
