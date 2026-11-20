"""Opt-in PII redactor for emails, Thai/international phones, cards, and Thai IDs.

Designed for logs and telemetry payloads; when `enabled=False` (default), input
passes through unmodified unless explicitly opted in.
"""

from __future__ import annotations

import re
from typing import Any, Final

from packages.contracts.common import JsonDict

EMAIL_REDACTED: Final[str] = "[EMAIL_REDACTED]"
PHONE_REDACTED: Final[str] = "[PHONE_REDACTED]"
CARD_REDACTED: Final[str] = "[CARD_REDACTED]"
THAI_ID_REDACTED: Final[str] = "[THAI_ID_REDACTED]"

_EMAIL_RE: Final[re.Pattern[str]] = re.compile(
    r"(?<![A-Za-z0-9._%+-])"
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
    r"(?![A-Za-z0-9.-])"
)
_THAI_ID_RE: Final[re.Pattern[str]] = re.compile(
    r"(?<![A-Za-z0-9.])"
    r"\d(?:[\s-]?\d){12}"
    r"(?![A-Za-z0-9.])"
)
_CARD_RE: Final[re.Pattern[str]] = re.compile(
    r"(?<![A-Za-z0-9.])"
    r"(?:\d[\s-]?){13,19}"
    r"(?![A-Za-z0-9.])"
)
_INTL_PHONE_RE: Final[re.Pattern[str]] = re.compile(
    r"(?<![A-Za-z0-9+])"
    r"\+[1-9]\d{0,2}(?:[\s.-]?\(?\d{1,4}\)?){2,6}"
    r"(?![A-Za-z0-9])"
)
_THAI_MOBILE_RE: Final[re.Pattern[str]] = re.compile(
    r"(?<![A-Za-z0-9.])"
    r"0[689]\d(?:[\s-]?\d{3}[\s-]?\d{4}|\d{7})"
    r"(?![A-Za-z0-9.])"
)
_THAI_LANDLINE_RE: Final[re.Pattern[str]] = re.compile(
    r"(?<![A-Za-z0-9.])"
    r"(?:02[\s-]?\d{3}[\s-]?\d{4}|0[3457]\d[\s-]\d{3}[\s-]?\d{3})"
    r"(?![A-Za-z0-9.])"
)


def _digits_only(value: str) -> str:
    """Strip non-digit characters from a candidate numeric string."""
    return "".join(ch for ch in value if ch.isdigit())


def _is_valid_thai_national_id(digits: str) -> bool:
    """Validate 13-digit Thai Citizen ID using mod-11 check digit."""
    if len(digits) != 13 or digits[0] in {"0", "9"}:
        return False
    weighted = sum(int(digits[i]) * (13 - i) for i in range(12))
    check_digit = (11 - (weighted % 11)) % 10
    return check_digit == int(digits[12])


def _passes_luhn(digits: str) -> bool:
    """Return True if `digits` passes the Luhn payment card checksum."""
    if not (13 <= len(digits) <= 19) or digits == "0" * len(digits):
        return False
    total = 0
    reverse_digits = digits[::-1]
    for idx, ch in enumerate(reverse_digits):
        num = int(ch)
        if idx % 2 == 1:
            num *= 2
            if num > 9:
                num -= 9
        total += num
    return total % 10 == 0


def _replace_thai_id(match: re.Match[str]) -> str:
    digits = _digits_only(match.group(0))
    if _is_valid_thai_national_id(digits):
        return THAI_ID_REDACTED
    return match.group(0)


def _replace_card(match: re.Match[str]) -> str:
    digits = _digits_only(match.group(0))
    if _passes_luhn(digits):
        return CARD_REDACTED
    return match.group(0)


def _replace_intl_phone(match: re.Match[str]) -> str:
    digits = _digits_only(match.group(0))
    if 8 <= len(digits) <= 15:
        return PHONE_REDACTED
    return match.group(0)


class PiiRedactor:
    """Configurable opt-in PII redactor for text and structured records."""

    def __init__(self, *, enabled: bool = False) -> None:
        self.enabled = enabled

    def redact_text(self, text: str) -> str:
        """Mask emails, Thai IDs, Luhn-valid cards, and Thai/international phones."""
        if not self.enabled or not text:
            return text
        redacted = _EMAIL_RE.sub(EMAIL_REDACTED, text)
        redacted = _THAI_ID_RE.sub(_replace_thai_id, redacted)
        redacted = _CARD_RE.sub(_replace_card, redacted)
        redacted = _INTL_PHONE_RE.sub(_replace_intl_phone, redacted)
        redacted = _THAI_MOBILE_RE.sub(PHONE_REDACTED, redacted)
        redacted = _THAI_LANDLINE_RE.sub(PHONE_REDACTED, redacted)
        return redacted

    def redact_structure(self, value: Any) -> Any:
        """Recursively mask PII strings inside nested dicts/lists/tuples."""
        if not self.enabled:
            return value
        if isinstance(value, str):
            return self.redact_text(value)
        if isinstance(value, dict):
            return {k: self.redact_structure(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.redact_structure(item) for item in value]
        if isinstance(value, tuple):
            return tuple(self.redact_structure(item) for item in value)
        return value

    def redact_dict(self, payload: JsonDict) -> JsonDict:
        """Return a copy of a JSON dict with PII masked when enabled."""
        result = self.redact_structure(payload)
        return dict(result) if isinstance(result, dict) else {}


def redact_pii(text: str, *, enabled: bool = False) -> str:
    """Convenience function to mask PII in `text` when `enabled=True`."""
    return PiiRedactor(enabled=enabled).redact_text(text)


def redact_pii_structure(value: Any, *, enabled: bool = False) -> Any:
    """Convenience function to mask PII in nested structures when `enabled=True`."""
    return PiiRedactor(enabled=enabled).redact_structure(value)
