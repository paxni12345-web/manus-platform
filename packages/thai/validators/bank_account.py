"""Thai commercial bank account format validator (format check only)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class BankAccountValidation:
    """Result of local bank account format validation (no external bank API)."""

    valid: bool
    bank_code: str
    normalized_digits: str
    reason: str | None = None


_BANK_LENGTHS: Final[dict[str, tuple[int, ...]]] = {
    "KBANK": (10,),
    "SCB": (10,),
    "BBL": (10,),
    "KTB": (10,),
    "BAY": (10,),
    "TTB": (10,),
    "GSB": (12, 15),
    "BAAC": (12,),
    "CIMB": (10,),
    "UOB": (10,),
}


def validate_bank_account(bank_code: str, account_no: str) -> BankAccountValidation:
    """Validate Thai bank account digit length for the given bank code."""
    code = bank_code.strip().upper()
    digits = "".join(ch for ch in account_no if ch.isdigit())
    allowed_lengths = _BANK_LENGTHS.get(code)
    if allowed_lengths is None:
        return BankAccountValidation(
            valid=False,
            bank_code=code,
            normalized_digits="",
            reason=f"Unsupported bank code: {code}",
        )
    if len(digits) not in allowed_lengths:
        return BankAccountValidation(
            valid=False,
            bank_code=code,
            normalized_digits="",
            reason=f"{code} account must be {allowed_lengths} digits",
        )
    return BankAccountValidation(
        valid=True,
        bank_code=code,
        normalized_digits=digits,
    )


__all__ = ["BankAccountValidation", "validate_bank_account"]
