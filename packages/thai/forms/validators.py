"""Pre-render field, checksum, and monetary validators for Thai formal forms.

Callers: packages/thai/forms/engine.py, forms/templates/*/render.py, and tests.
Constraints: Never stores or echoes raw 13-digit Thai IDs in issues or logs.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """Single validation problem anchored to a form field path."""

    field: str
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class FormValidationResult:
    """Aggregate result returned by validate_form_data."""

    valid: bool
    issues: tuple[ValidationIssue, ...] = ()


def _digits_only(raw: str) -> str:
    return "".join(ch for ch in raw if ch.isdigit())


def _is_valid_mod11_13digits(raw: str) -> bool:
    stripped = raw.strip()
    if not stripped:
        return False
    for ch in stripped:
        if not (ch.isdigit() or ch in "- "):
            return False
    digits = _digits_only(stripped)
    if len(digits) != 13 or digits == "0" * 13:
        return False
    total = sum(int(digits[idx]) * (13 - idx) for idx in range(12))
    check = (11 - (total % 11)) % 10
    return check == int(digits[12])


def validate_thai_id_checksum(digits: str) -> bool:
    """Validate 13-digit Thai National ID using mod-11 checksum without storing."""
    return _is_valid_mod11_13digits(digits)


def validate_tax_id(tax_id: str) -> bool:
    """Validate 13-digit Thai Revenue Department Tax ID using mod-11 checksum."""
    return _is_valid_mod11_13digits(tax_id)


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple, dict, set)):
        return len(value) == 0
    return False


def validate_form_data(
    required_fields: Sequence[str],
    payload: Mapping[str, Any],
    *,
    tax_id_fields: Sequence[str] = (),
    national_id_fields: Sequence[str] = (),
    amount_fields: Sequence[str] = (),
) -> FormValidationResult:
    """Validate required fields, Thai tax/national IDs, and non-negative amounts."""
    issues: list[ValidationIssue] = []

    for field in required_fields:
        if field not in payload or _is_missing(payload[field]):
            issues.append(
                ValidationIssue(
                    field=field,
                    code="missing_required",
                    message=f"Required field '{field}' is missing or empty.",
                )
            )

    for field in tax_id_fields:
        val = payload.get(field)
        if val is not None and not validate_tax_id(str(val)):
            issues.append(
                ValidationIssue(
                    field=field,
                    code="invalid_tax_id",
                    message=f"Field '{field}' failed 13-digit Thai Tax ID check.",
                )
            )

    for field in national_id_fields:
        val = payload.get(field)
        if val is not None and not validate_thai_id_checksum(str(val)):
            issues.append(
                ValidationIssue(
                    field=field,
                    code="invalid_national_id",
                    message=(f"Field '{field}' failed 13-digit National ID checksum."),
                )
            )

    for field in amount_fields:
        val = payload.get(field)
        if val is None or isinstance(val, bool):
            if val is not None:
                issues.append(
                    ValidationIssue(
                        field=field,
                        code="invalid_amount",
                        message=f"Field '{field}' must be a valid decimal amount.",
                    )
                )
            continue
        try:
            dec = Decimal(str(val))
        except (InvalidOperation, ValueError):
            issues.append(
                ValidationIssue(
                    field=field,
                    code="invalid_amount",
                    message=f"Field '{field}' must be a valid decimal amount.",
                )
            )
            continue
        if not dec.is_finite() or dec < Decimal("0"):
            issues.append(
                ValidationIssue(
                    field=field,
                    code="negative_amount",
                    message=f"Field '{field}' must be finite and non-negative.",
                )
            )

    return FormValidationResult(valid=len(issues) == 0, issues=tuple(issues))


__all__ = [
    "FormValidationResult",
    "ValidationIssue",
    "validate_form_data",
    "validate_tax_id",
    "validate_thai_id_checksum",
]
