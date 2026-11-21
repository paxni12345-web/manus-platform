"""Unit tests for evals/graders/thai_check.py."""

from __future__ import annotations

from pathlib import Path

from evals.grader_base import EvalTargetContext
from evals.graders.thai_check import ThaiCheckGrader


async def test_thai_check_valid_and_invalid_samples(tmp_path: Path) -> None:
    """Passes valid Thai + BE/CE text and catches orphaned marks or wrong BE year."""
    grader = ThaiCheckGrader()
    ctx_ok = EvalTargetContext(
        task_id="E008",
        workspace_dir=tmp_path,
        final_summary="รายงานตลาดกาแฟไทย ปี พ.ศ. 2569 (ค.ศ. 2026)",
    )
    assert (await grader.grade(ctx_ok, {"check_buddhist_era": True})).passed is True

    ctx_bad_be = EvalTargetContext(
        task_id="E008",
        workspace_dir=tmp_path,
        final_summary="ปี พ.ศ. 2568 ตรงกับ ค.ศ. 2026",
    )
    assert (
        await grader.grade(ctx_bad_be, {"check_buddhist_era": True})
    ).passed is False

    ctx_orphan = EvalTargetContext(
        task_id="E008",
        workspace_dir=tmp_path,
        final_summary="ภาษาไทย \u0e48 ผิดตำแหน่ง",
    )
    assert (await grader.grade(ctx_orphan, {})).passed is False
