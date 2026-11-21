"""Unit tests for evals/graders/xlsx_check.py."""

from __future__ import annotations

from pathlib import Path

import openpyxl  # type: ignore[import-untyped]

from evals.grader_base import EvalTargetContext
from evals.graders.xlsx_check import XlsxCheckGrader


async def test_xlsx_check_detects_ref_error_and_valid_formulas(tmp_path: Path) -> None:
    """Passes valid formula workbook and catches #REF! errors."""
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Assumptions"
    ws["A1"] = 100
    ws["A2"] = "=A1*2"
    good_path = tmp_path / "good.xlsx"
    wb.save(good_path)

    ctx = EvalTargetContext(task_id="E041", workspace_dir=tmp_path)
    grader = XlsxCheckGrader()
    ok = await grader.grade(
        ctx,
        {
            "path": "good.xlsx",
            "require_formulas": True,
            "required_sheets": ["Assumptions"],
        },
    )
    assert ok.passed is True

    ws["B1"] = "=#REF!"
    bad_path = tmp_path / "bad.xlsx"
    wb.save(bad_path)
    bad = await grader.grade(ctx, {"path": "bad.xlsx", "no_errors": True})
    assert bad.passed is False
    assert "Assumptions!B1" in bad.notes
