"""Unit tests for packages/docgen/pdf/builder.py."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from packages.docgen.pdf.builder import PdfBuilder


def test_pdf_builder_creates_readable_multipage_pdf(tmp_path: Path) -> None:
    out = tmp_path / "doc.pdf"
    spec = {
        "title": "System Report",
        "blocks": [
            {"type": "cover", "title": "System Report", "subtitle": "2026"},
            {"type": "heading", "text": "Introduction"},
            {"type": "paragraph", "text": "All systems operational."},
            {
                "type": "table",
                "headers": ["Service", "Status"],
                "rows": [["API", "OK"]],
            },
        ],
    }
    PdfBuilder().build(spec, out)
    assert out.is_file()

    reader = PdfReader(str(out))
    assert len(reader.pages) == 2
    assert "System Report" in (reader.pages[0].extract_text() or "")
