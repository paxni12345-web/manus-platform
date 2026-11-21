"""Unit tests for packages/docgen/common/validators.py."""

from __future__ import annotations

from packages.docgen.common.validators import (
    ValidationSeverity,
    check_image_ref,
    check_min_font_size,
    check_text_overflow,
)


def test_check_text_overflow_detects_long_text() -> None:
    long_text = " ".join(["overflow"] * 60)
    issue = check_text_overflow(
        long_text,
        box_width_pt=120.0,
        box_height_pt=40.0,
        font_size_pt=14.0,
        location="slide:1",
    )
    assert issue is not None
    assert issue.code == "TEXT_OVERFLOW"
    assert issue.location == "slide:1"

    ok = check_text_overflow(
        "Short",
        box_width_pt=200.0,
        box_height_pt=100.0,
        font_size_pt=12.0,
        location="slide:1",
    )
    assert ok is None


def test_min_font_and_broken_image_checks() -> None:
    font_issue = check_min_font_size(10.0, min_pt=14.0, location="slide:2")
    assert font_issue is not None
    assert font_issue.code == "FONT_TOO_SMALL"

    img_issues = check_image_ref(b"not-an-image", alt_text="", location="slide:3")
    codes = {i.code for i in img_issues}
    assert codes == {"MISSING_ALT_TEXT", "BROKEN_IMAGE"}
    assert any(i.severity == ValidationSeverity.error for i in img_issues)
