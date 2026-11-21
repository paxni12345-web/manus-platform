"""Unit tests for packages/docgen/docx/toc.py."""

from __future__ import annotations

from docx import Document

from packages.docgen.docx.toc import add_table_of_contents, number_headings


def test_toc_includes_all_numbered_headings() -> None:
    entries = number_headings([(1, "Intro"), (2, "Scope"), (1, "Conclusion")])
    assert [e.number for e in entries] == ["1", "1.1", "2"]

    doc = Document()
    add_table_of_contents(doc, entries)
    texts = [p.text for p in doc.paragraphs]
    assert any("1 Intro" in t for t in texts)
    assert any("1.1 Scope" in t for t in texts)
    assert any("2 Conclusion" in t for t in texts)
