"""Unit tests for packages/docgen/docx/citations.py."""

from __future__ import annotations

from docx import Document

from packages.docgen.docx.citations import Citation, append_bibliography


def test_every_citation_appears_in_bibliography() -> None:
    doc = Document()
    cits = [
        Citation(id="c1", title="Agent Systems", author="Doe, J.", year="2025"),
        Citation(
            id="c2",
            title="Thai NLP Guide",
            author="Somchai",
            year="2026",
            url="https://example.com",
        ),
    ]
    rendered = append_bibliography(doc, cits)
    assert len(rendered) == 2
    full_text = "\n".join(p.text for p in doc.paragraphs)
    assert "[1] Doe, J. (2025). Agent Systems" in full_text
    assert "[2] Somchai. (2026). Thai NLP Guide" in full_text
