"""Unit tests for packages/docgen/common/layout.py."""

from __future__ import annotations

from packages.docgen.common.layout import (
    estimate_text_height_pt,
    is_thai_char,
    segment_thai_words,
    wrap_text,
)


def test_long_thai_text_wraps_without_splitting_combining_marks() -> None:
    text = "รายงานสรุปผลการดำเนินงานประจำปีงบประมาณสำหรับผู้บริหารระดับสูงและทีมงาน"
    lines = wrap_text(text, max_width_pt=120.0, font_size_pt=12.0)
    assert len(lines) >= 2
    assert "".join(lines) == text
    for line in lines:
        assert line
        # First character of a wrapped line must not be a combining tone mark.
        assert ord(line[0]) not in {0x0E48, 0x0E49, 0x0E4A, 0x0E4B, 0x0E31, 0x0E34}


def test_thai_segmentation_and_height_estimation() -> None:
    assert is_thai_char("ก")
    assert not is_thai_char("A")
    tokens = segment_thai_words("สวัสดีครับ world")
    assert len(tokens) >= 2
    height = estimate_text_height_pt(
        "Hello\nWorld", max_width_pt=200.0, font_size_pt=12.0
    )
    assert height > 24.0
