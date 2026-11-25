"""Unit tests for packages.thai.validators.national_id and tax_id."""

from __future__ import annotations

from packages.thai.validators.bank_account import validate_bank_account
from packages.thai.validators.national_id import mask_thai_id, validate_national_id
from packages.thai.validators.tax_id import validate_thai_tax_id


def _make_valid_id(prefix12: str) -> str:
    total = sum(int(prefix12[i]) * (13 - i) for i in range(12))
    check = (11 - (total % 11)) % 10
    return f"{prefix12}{check}"


def test_national_id_and_tax_id_checksum() -> None:
    valid = _make_valid_id("110170020345")
    bad = f"{valid[:-1]}{(int(valid[-1]) + 1) % 10}"
    assert validate_national_id(valid) is True
    assert validate_national_id(bad) is False
    assert validate_national_id("0" * 13) is False
    assert validate_thai_tax_id(valid) is True
    assert mask_thai_id(valid) == f"x-xxxx-xxxxx-xx-{valid[-1]}"


def test_bank_account_format_validation() -> None:
    assert validate_bank_account("KBANK", "123-4-56789-0").valid is True
    assert validate_bank_account("GSB", "123456789012").valid is True
    assert validate_bank_account("SCB", "12345").valid is False
