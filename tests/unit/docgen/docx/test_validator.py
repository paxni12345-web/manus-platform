"""Unit tests for packages/docgen/docx/validator.py."""

from __future__ import annotations

from packages.docgen.docx.validator import validate_docx_spec


def test_docx_validator_detects_empty_paragraphs_heading_skip_and_missing_alt() -> None:
    blocks: list[dict[str, object]] = [
        {"type": "heading", "level": 1, "text": "Start"},
        {"type": "heading", "level": 3, "text": "Skipped H2"},
        {"type": "paragraph", "text": ""},
        {"type": "paragraph", "text": "  "},
        {"type": "image", "path": "fig1.png"},
    ]
    res = validate_docx_spec(blocks)
    codes = {i.code for i in res.issues}
    assert "HEADING_LEVEL_SKIP" in codes
    assert "CONSECUTIVE_EMPTY_PARAGRAPHS" in codes
    assert "MISSING_ALT_TEXT" in codes
