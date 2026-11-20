"""Unit tests for evals/graders/cost_check.py."""

from __future__ import annotations

from pathlib import Path

from evals.grader_base import EvalTargetContext
from evals.graders.cost_check import CostCheckGrader


async def test_cost_check_within_and_over_budget(tmp_path: Path) -> None:
    """Passes when spent_usd <= max_usd and fails clearly when budget exceeded."""
    grader = CostCheckGrader()
    ok_ctx = EvalTargetContext(
        task_id="T18",
        workspace_dir=tmp_path,
        spent_usd=0.055,
        steps=12,
        elapsed_seconds=5.2,
    )
    ok = await grader.grade(
        ok_ctx, {"max_usd": 0.06, "max_steps": 80, "max_seconds": 300}
    )
    assert ok.passed is True
    assert ok.score == 1.0

    over_ctx = ok_ctx.model_copy(update={"spent_usd": 0.12})
    bad = await grader.grade(over_ctx, {"max_usd": 0.06})
    assert bad.passed is False
    assert bad.score == 0.0
    assert "spent_usd" in bad.notes


async def test_cost_check_enforces_steps_and_seconds(tmp_path: Path) -> None:
    """Rejects runs exceeding max_steps or max_seconds."""
    grader = CostCheckGrader()
    ctx = EvalTargetContext(
        task_id="T17",
        workspace_dir=tmp_path,
        spent_usd=0.02,
        steps=50,
        elapsed_seconds=400.0,
    )
    res = await grader.grade(
        ctx, {"max_usd": 0.50, "max_steps": 25, "max_seconds": 180}
    )
    assert res.passed is False
    assert "steps" in res.notes
    assert "elapsed" in res.notes
