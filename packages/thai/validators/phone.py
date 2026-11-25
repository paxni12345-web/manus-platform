"""Thai mobile and landline phone number validator and normalizer."""

from __future__ import annotations

import re
from typing import Final, Literal

PhoneKind = Literal["mobile", "landline"]

_MOBILE_RE: Final[re.Pattern[str]] = re.compile(r"^0[689]\d{8}$")
_BKK_LANDLINE_RE: Final[re.Pattern[str]] = re.compile(r"^02\d{7}$")
_REGIONAL_LANDLINE_RE: Final[re.Pattern[str]] = re.compile(r"^0[3457]\d{7}$")


def normalize_thai_phone_digits(raw: str) -> str:
    """Normalize +66 / 66 / spaces / hyphens into local 0-prefixed digit string."""
    digits = "".join(ch for ch in raw if ch.isdigit())
    if digits.startswith("66") and len(digits) in {10, 11}:
        digits = "0" + digits[2:]
    return digits


def classify_thai_phone(raw: str) -> PhoneKind | None:
    """Return 'mobile', 'landline', or None if invalid Thai phone number."""
    digits = normalize_thai_phone_digits(raw)
    if _MOBILE_RE.match(digits):
        return "mobile"
    if _BKK_LANDLINE_RE.match(digits) or _REGIONAL_LANDLINE_RE.match(digits):
        return "landline"
    return None


def validate_thai_phone(raw: str) -> bool:
    """Return True if raw is a valid Thai mobile or landline number."""
    return classify_thai_phone(raw) is not None


def format_thai_phone(raw: str, *, style: Literal["local", "e164"] = "local") -> str:
    """Format a valid Thai phone number as local ('081-234-5678') or '+66812345678'."""
    digits = normalize_thai_phone_digits(raw)
    kind = classify_thai_phone(digits)
    if kind is None:
        raise ValueError("Invalid Thai phone number")
    if style == "e164":
        return f"+66{digits[1:]}"
    if kind == "mobile":
        return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"
    if digits.startswith("02"):
        return f"{digits[:2]}-{digits[2:5]}-{digits[5:]}"
    return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"


__all__ = [
    "PhoneKind",
    "classify_thai_phone",
    "format_thai_phone",
    "normalize_thai_phone_digits",
    "validate_thai_phone",
]
