"""Unit tests for packages/docgen/pdf/merge_split.py."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from packages.docgen.pdf.builder import PdfBuilder
from packages.docgen.pdf.merge_split import merge_pdfs, rotate_pdf, split_pdf


def test_merge_split_and_rotate_pdf(tmp_path: Path) -> None:
    p1 = tmp_path / "a.pdf"
    p2 = tmp_path / "b.pdf"
    PdfBuilder().build(
        {"title": "Doc A", "blocks": [{"type": "paragraph", "text": "A"}]}, p1
    )
    PdfBuilder().build(
        {
            "title": "Doc B",
            "blocks": [
                {"type": "paragraph", "text": "B1"},
                {"type": "page_break"},
                {"type": "paragraph", "text": "B2"},
            ],
        },
        p2,
    )

    merged = tmp_path / "merged.pdf"
    merge_pdfs([p1, p2], merged)
    assert len(PdfReader(str(merged)).pages) == 3

    split_dir = tmp_path / "split"
    parts = split_pdf(merged, split_dir)
    assert len(parts) == 3

    rotated = tmp_path / "rotated.pdf"
    rotate_pdf(p1, rotated, degrees=90)
    assert PdfReader(str(rotated)).pages[0].get("/Rotate") == 90
