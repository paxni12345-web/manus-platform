"""Unit tests for evals/graders/pdf_check.py."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pypdf import PdfWriter

from evals.grader_base import EvalTargetContext
from evals.graders.pdf_check import PdfCheckGrader


def _write_minimal_pdf(path: Path, pages_lines: list[str]) -> None:
    """Build a valid multi-page PDF containing Helvetica ASCII text streams."""
    writer = PdfWriter()
    for text in pages_lines:
        page = writer.add_blank_page(width=612, height=792)
        safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode("latin-1")
        from pypdf.generic import (
            DecodedStreamObject,
            DictionaryObject,
            NameObject,
        )

        font_dict = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        font_ref = writer._add_object(font_dict)
        res = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
        )
        page[NameObject("/Resources")] = res
        content = DecodedStreamObject()
        content.set_data(stream)
        page[NameObject("/Contents")] = writer._add_object(content)
    with path.open("wb") as fh:
        writer.write(fh)


async def test_pdf_check_real_pypdf_page_count_and_text(tmp_path: Path) -> None:
    """Verifies min_pages and require_text on a real pypdf-generated PDF."""
    grader = PdfCheckGrader()
    pdf_path = tmp_path / "solar_report.pdf"
    _write_minimal_pdf(pdf_path, ["Solar page 1", "Solar page 2", "References"])
    ctx = EvalTargetContext(task_id="T06", workspace_dir=tmp_path)

    ok = await grader.grade(
        ctx, {"path": "solar_report.pdf", "min_pages": 3, "require_text": True}
    )
    assert ok.passed is True
    assert ok.details["page_count"] == 3

    too_short = await grader.grade(ctx, {"path": "solar_report.pdf", "min_pages": 5})
    assert too_short.passed is False
    assert "pages 3 < min_pages 5" in too_short.notes


async def test_pdf_check_thai_glyphs_and_tofu_detection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Detects Thai script coverage and fails when replacement tofu glyphs appear."""
    grader = PdfCheckGrader()
    (tmp_path / "th.pdf").write_bytes(b"%PDF-1.4\n")
    ctx = EvalTargetContext(task_id="T22", workspace_dir=tmp_path)

    class _FakeReader:
        def __init__(self, _path: str) -> None:
            self.pages = [
                SimpleNamespace(extract_text=lambda: "เศรษฐกิจดิจิทัล 2026"),
                SimpleNamespace(extract_text=lambda: "สรุปผลสำหรับประเทศไทย"),
            ]

    monkeypatch.setattr("pypdf.PdfReader", _FakeReader)
    ok = await grader.grade(
        ctx,
        {
            "path": "th.pdf",
            "min_pages": 2,
            "require_thai_glyphs": True,
            "no_tofu_glyphs": True,
        },
    )
    assert ok.passed is True

    class _TofuReader:
        def __init__(self, _path: str) -> None:
            self.pages = [
                SimpleNamespace(extract_text=lambda: "เศรษฐกิจ \ufffd tofu"),
                SimpleNamespace(extract_text=lambda: "หน้าสอง"),
            ]

    def _bad_reader(p: Any) -> _TofuReader:
        return _TofuReader(p)

    monkeypatch.setattr("pypdf.PdfReader", _bad_reader)
    bad = await grader.grade(
        ctx,
        {
            "path": "th.pdf",
            "min_pages": 2,
            "require_thai_glyphs": True,
            "no_tofu_glyphs": True,
        },
    )
    assert bad.passed is False
    assert "tofu" in bad.notes.lower()
