"""Unit tests for evals/graders/docx_check.py."""

from __future__ import annotations

from pathlib import Path

import docx

from evals.grader_base import EvalTargetContext
from evals.graders.docx_check import DocxCheckGrader


async def test_docx_check_valid_and_missing_toc(tmp_path: Path) -> None:
    """Checks headings, table count, and TOC presence on generated .docx files."""
    doc_path = tmp_path / "report.docx"
    d = docx.Document()
    d.add_paragraph("สารบัญ")
    d.add_heading("บทนำ", level=1)
    d.add_heading("สรุป", level=1)
    d.add_table(rows=2, cols=2)
    d.save(str(doc_path))

    ctx = EvalTargetContext(task_id="E039", workspace_dir=tmp_path)
    grader = DocxCheckGrader()
    ok = await grader.grade(
        ctx,
        {
            "path": "report.docx",
            "require_toc": True,
            "min_headings": 2,
            "min_tables": 1,
        },
    )
    assert ok.passed is True

    fail = await grader.grade(
        ctx, {"path": "report.docx", "min_headings": 5, "min_tables": 2}
    )
    assert fail.passed is False
    assert fail.score == 0.0
