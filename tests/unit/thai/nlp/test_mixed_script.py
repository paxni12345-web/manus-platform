"""Unit tests for packages.thai.nlp.mixed_script."""

from __future__ import annotations

from packages.thai.nlp.mixed_script import format_mixed_script


def test_format_mixed_script_spacing() -> None:
    assert format_mixed_script("ใช้งานAPIจำนวน10ครั้ง") == "ใช้งาน API จำนวน 10 ครั้ง"
    assert format_mixed_script("ราคา ( 100 บาท ) , ครบ") == "ราคา (100 บาท), ครบ"
    assert format_mixed_script("") == ""
