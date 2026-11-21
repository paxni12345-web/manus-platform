"""Unit tests for packages/docgen/pdf/thai_shaping.py."""

from __future__ import annotations

from packages.docgen.pdf.thai_shaping import shape_thai_text, wrap_thai_pdf_lines


def test_thai_shaping_reorders_tone_marks_and_detects_floating_marks() -> None:
    # Tone mark placed before above-vowel gets reordered cleanly.
    reordered = shape_thai_text("ก\u0e49\u0e35")
    assert reordered.text == "ก\u0e35\u0e49"
    assert reordered.had_floating_marks is False

    floating = shape_thai_text("\u0e48hello")
    assert floating.had_floating_marks is True

    lines = wrap_thai_pdf_lines("สวัสดีประเทศไทยสำหรับระบบอัตโนมัติ", max_width_pt=90.0)
    assert len(lines) >= 2
