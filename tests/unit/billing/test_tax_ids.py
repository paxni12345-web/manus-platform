"""Unit tests for encrypted/tokenized tax IDs and log-leak prevention."""

from __future__ import annotations

import pytest

from packages.billing.tax_ids import (
    TaxIdVault,
    mask_tax_id,
    validate_thai_tax_id,
)
from packages.contracts.errors import AppError


def _make_valid_thai_id(prefix12: str = "010555601234") -> str:
    digits = [int(ch) for ch in prefix12]
    check = (11 - (sum(digits[i] * (13 - i) for i in range(12)) % 11)) % 10
    return f"{prefix12}{check}"


def test_thai_tax_id_validation_and_masking() -> None:
    valid_id = _make_valid_thai_id()
    assert validate_thai_tax_id(valid_id) is True
    assert validate_thai_tax_id("1234567890123") is False
    assert mask_tax_id(valid_id).endswith(valid_id[-4:])
    assert valid_id[:6] not in mask_tax_id(valid_id)


def test_vault_encrypts_and_never_leaks_raw_tax_id_in_str_or_repr() -> None:
    raw_id = _make_valid_thai_id()
    vault = TaxIdVault(b"0123456789abcdef0123456789abcdef")
    stored = vault.store("TH", raw_id)

    assert raw_id not in repr(stored)
    assert raw_id not in str(stored)
    assert raw_id not in stored.ciphertext
    assert stored.token.startswith("tid_")
    assert vault.reveal(stored) == raw_id


def test_invalid_tax_id_rejected() -> None:
    vault = TaxIdVault(b"0123456789abcdef0123456789abcdef")
    with pytest.raises(AppError):
        vault.store("TH", "not-a-tax-id")
