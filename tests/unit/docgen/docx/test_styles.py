"""Unit tests for packages/docgen/docx/styles.py."""

from __future__ import annotations

from docx import Document

from packages.docgen.docx.styles import apply_theme_styles


def test_styles_applied_from_theme() -> None:
    doc = Document()
    theme = apply_theme_styles(doc, "vivid")
    assert theme.name == "vivid"
    assert doc.styles["Normal"].font.name == "Sarabun"
    assert doc.styles["Title"].font.name == "Noto Sans Thai"
    assert "Code" in doc.styles
    assert "Quote" in doc.styles
