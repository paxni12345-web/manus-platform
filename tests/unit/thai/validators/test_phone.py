"""Unit tests for packages.thai.validators.phone."""

from __future__ import annotations

from packages.thai.validators.phone import format_thai_phone, validate_thai_phone


def test_phone_normalization_and_validation() -> None:
    assert validate_thai_phone("081-234-5678") is True
    assert validate_thai_phone("+66 81 234 5678") is True
    assert validate_thai_phone("02-123-4567") is True
    assert validate_thai_phone("011-234-5678") is False

    assert format_thai_phone("+66812345678", style="local") == "081-234-5678"
    assert format_thai_phone("0812345678", style="e164") == "+66812345678"
    assert format_thai_phone("021234567", style="local") == "02-123-4567"
