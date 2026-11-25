"""Unit tests for packages.thai.nlp.segment."""

from __future__ import annotations

from packages.thai.nlp.segment import segment_words


def test_segment_preserves_custom_brand_words() -> None:
    text = "สั่งซื้อสินค้ากับมานัสเอไอได้ที่กรุงเทพมหานคร"
    tokens = segment_words(text, custom_words=["มานัสเอไอ"])
    assert "มานัสเอไอ" in tokens
    assert "กรุงเทพมหานคร" in tokens
    assert "สินค้า" in tokens


def test_segment_mixed_script() -> None:
    tokens = segment_words("ราคา 1500 บาท")
    assert tokens == ["ราคา", "1500", "บาท"]
    assert segment_words("") == []
