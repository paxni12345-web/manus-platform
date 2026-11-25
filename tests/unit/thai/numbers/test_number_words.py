"""Unit tests for packages.thai.numbers.number_words."""

from __future__ import annotations

from decimal import Decimal

from packages.thai.numbers.number_words import (
    baht_text,
    number_to_thai_words,
    thai_words_to_number,
)


def test_number_to_thai_words_examples() -> None:
    assert number_to_thai_words(0) == "ศูนย์"
    assert number_to_thai_words(11) == "สิบเอ็ด"
    assert number_to_thai_words(21) == "ยี่สิบเอ็ด"
    assert number_to_thai_words(101) == "หนึ่งร้อยเอ็ด"
    assert baht_text(1000000) == "หนึ่งล้านบาทถ้วน"
    assert baht_text("1000000.25") == "หนึ่งล้านบาทยี่สิบห้าสตางค์"
    assert baht_text(0) == "ศูนย์บาทถ้วน"


def test_thai_words_to_number_roundtrip() -> None:
    assert thai_words_to_number("ศูนย์") == Decimal("0")
    assert thai_words_to_number("สิบเอ็ด") == Decimal("11")
    assert thai_words_to_number("ยี่สิบเอ็ด") == Decimal("21")
    assert thai_words_to_number("หนึ่งร้อยเอ็ด") == Decimal("101")
    assert thai_words_to_number("หนึ่งล้านบาทยี่สิบห้าสตางค์") == Decimal("1000000.25")
