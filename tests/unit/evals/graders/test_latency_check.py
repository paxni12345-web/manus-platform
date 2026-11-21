"""Unit tests for evals/graders/latency_check.py."""

from __future__ import annotations

from pathlib import Path

from evals.grader_base import EvalTargetContext
from evals.graders.latency_check import LatencyCheckGrader


async def test_latency_check_passes_within_limit_and_fails_over(tmp_path: Path) -> None:
    """Fails when elapsed_seconds or ttft_seconds exceeds configured bounds."""
    grader = LatencyCheckGrader()
    ctx_ok = EvalTargetContext(
        task_id="E094",
        workspace_dir=tmp_path,
        elapsed_seconds=3.2,
        extra={"ttft_seconds": 0.8},
    )
    assert (
        await grader.grade(ctx_ok, {"max_seconds": 5.0, "max_ttft_seconds": 1.0})
    ).passed is True

    ctx_slow = EvalTargetContext(
        task_id="E094",
        workspace_dir=tmp_path,
        elapsed_seconds=12.5,
    )
    res_bad = await grader.grade(ctx_slow, {"max_seconds": 10.0})
    assert res_bad.passed is False
    assert "12.500s > 10.000s" in res_bad.notes
