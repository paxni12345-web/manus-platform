"""Unit tests for packages/docgen/pptx/validator.py."""

from __future__ import annotations

from packages.docgen.pptx.builder import DeckSpec, SlideSpec
from packages.docgen.pptx.validator import validate_deck


def test_validator_reports_bullet_font_overflow_and_missing_alt() -> None:
    spec = DeckSpec(
        title="Bad Deck",
        slides=[
            SlideSpec(
                layout="bullets",
                data={
                    "title": "Too Dense",
                    "font_size_pt": 12,
                    "bullets": [f"Item {i} " + ("word " * 60) for i in range(12)],
                },
            ),
            SlideSpec(
                layout="image+caption",
                data={"title": "Photo", "image_path": "x.png"},
            ),
        ],
    )
    res = validate_deck(spec)
    codes = {issue.code for issue in res.issues}
    assert "FONT_TOO_SMALL" in codes
    assert "TOO_MANY_BULLETS" in codes
    assert "TEXT_OVERFLOW" in codes
    assert "MISSING_ALT_TEXT" in codes
