"""Unit tests for browser_ext2.input_thai."""

from __future__ import annotations

from packages.sandbox.toolserver.browser_ext2.input_thai import (
    prepare_thai_input,
    verify_thai_roundtrip,
)


def test_long_thai_text_preserves_vowels_and_tone_marks() -> None:
    long_thai = (
        "สวัสดีครับ นี่คือข้อความภาษาไทยที่ยาวเพื่อทดสอบการพิมพ์สระและวรรณยุกต์ "
        "เช่น กุ้งหอยปูปลาน้ำจิ้มรสเด็ด ที่ศูนย์การค้าใจกลางกรุงเทพมหานครฯ"
    )
    plan = prepare_thai_input(long_thai, contenteditable=True)
    assert plan.valid is True
    assert plan.target_kind == "contenteditable"
    assert "".join(plan.clusters) == plan.normalized_text
    assert verify_thai_roundtrip(long_thai, "".join(plan.clusters)) is True


def test_normalizes_decomposed_sara_am() -> None:
    decomposed = "ท\u0e4d\u0e32งาน"
    assert verify_thai_roundtrip("ทำงาน", decomposed) is True
