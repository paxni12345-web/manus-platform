"""Unit tests for packages/docgen/docx/builder.py."""

from __future__ import annotations

from pathlib import Path

from docx import Document

from packages.docgen.docx.builder import DocBuilder


def test_doc_builder_creates_valid_docx_structure(tmp_path: Path) -> None:
    out = tmp_path / "report.docx"
    spec = {
        "title": "Annual Report",
        "theme": "clean-light",
        "toc": True,
        "header": "Internal",
        "footer": "2026",
        "blocks": [
            {"type": "heading", "level": 1, "text": "Overview", "numbered": True},
            {"type": "paragraph", "text": "รายงานสรุปผลประจำปี"},
            {"type": "list", "ordered": False, "items": ["Alpha", "Beta"]},
            {
                "type": "table",
                "headers": ["Metric", "Value"],
                "rows": [["Users", "1200"]],
            },
            {"type": "quote", "text": "Quality first."},
            {"type": "code", "text": "print('ok')"},
            {"type": "page_break"},
        ],
        "citations": [{"id": "1", "title": "Spec", "author": "Team", "year": "2026"}],
    }
    DocBuilder().build(spec, out)
    assert out.is_file()

    opened = Document(str(out))
    texts = [p.text for p in opened.paragraphs]
    assert any("Annual Report" in t for t in texts)
    assert any("1 Overview" in t for t in texts)
    assert len(opened.tables) == 1
