"""Unit tests for packages.thai.nlp.register_convert."""

from __future__ import annotations

from packages.thai.nlp.register import RegisterLevel
from packages.thai.nlp.register_convert import convert_register


def test_convert_register_preserves_numbers_and_particle_choice() -> None:
    src = "ผมขอส่งไฟล์ 2026 ให้สมชายช่วยหน่อยนะ"
    formal_none = convert_register(src, target=RegisterLevel.formal, particle="none")
    assert "2026" in formal_none
    assert "สมชาย" in formal_none
    assert "ครับ" not in formal_none
    assert "ค่ะ" not in formal_none
    assert "นะ" not in formal_none

    formal_krap = convert_register(src, target="formal", particle="ครับ")
    assert formal_krap.endswith("ครับ")
