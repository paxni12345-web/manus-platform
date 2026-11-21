"""Unit tests for packages/docgen/pdf/validator.py."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfWriter

from packages.docgen.pdf.builder import PdfBuilder
from packages.docgen.pdf.validator import validate_pdf_file


def test_pdf_validator_detects_missing_font_and_validates_good_pdf(
    tmp_path: Path,
) -> None:
    good = tmp_path / "good.pdf"
    PdfBuilder().build(
        {"title": "Valid", "blocks": [{"type": "paragraph", "text": "OK"}]}, good
    )
    res_good = validate_pdf_file(good)
    assert res_good.ok is True
    assert "Helvetica" in res_good.fonts

    blank = tmp_path / "blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    with blank.open("wb") as fh:
        writer.write(fh)
    res_blank = validate_pdf_file(blank, require_fonts=True)
    assert res_blank.ok is False
    assert any(i.code == "MISSING_FONT" for i in res_blank.issues)
