"""Unit tests for packages.thai.nlp.collation."""

from __future__ import annotations

from packages.thai.nlp.collation import thai_sorted


def test_thai_sorted_dictionary_order() -> None:
    words = ["แมว", "ไก่", "ขวด", "งู", "เก้าอี้"]
    result = thai_sorted(words)
    # ก (ไก่, เก้าอี้) < ข (ขวด) < ง (งู) < ม (แมว)
    assert result.index("ไก่") < result.index("ขวด")
    assert result.index("เก้าอี้") < result.index("ขวด")
    assert result.index("ขวด") < result.index("งู")
    assert result.index("งู") < result.index("แมว")
