"""Global PII classifier: email, international phone, passport, credit card (Luhn)."""

from __future__ import annotations

import re

from packages.enterprise.dlp.classifiers import ClassifierMatch, make_match

_EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b")
_INTL_PHONE_RE = re.compile(
    r"(?<!\d)\+(?!66)[1-9]\d{0,2}[-\s.]?\(?\d{2,4}\)?[-\s.]?\d{3,4}[-\s.]?\d{3,4}(?!\d)"
)
_PASSPORT_RE = re.compile(
    r"(?:passport|พาสปอร์ต|หนังสือเดินทาง)[\s:=#-]{0,16}([A-Z]{1,2}\d{6,8})\b",
    re.IGNORECASE,
)
_CARD_RE = re.compile(r"(?<!\d)(\d(?:[-\s]?\d){12,18})(?!\d)")


def is_valid_luhn(number: str) -> bool:
    """Validate a payment card number using the Luhn mod-10 algorithm."""
    digits = re.sub(r"\D", "", number)
    if not (13 <= len(digits) <= 19):
        return False
    total = 0
    reverse = digits[::-1]
    for idx, ch in enumerate(reverse):
        val = int(ch)
        if idx % 2 == 1:
            val *= 2
            if val > 9:
                val -= 9
        total += val
    return total % 10 == 0


class GlobalPiiClassifier:
    """Detects global PII categories with Luhn verification for cards."""

    def classify(self, text: str) -> list[ClassifierMatch]:
        """Scan text for emails, international phones, passports, and cards."""
        matches: list[ClassifierMatch] = []

        for m in _EMAIL_RE.finditer(text):
            matches.append(
                make_match("pii_email", text, m.start(), m.end(), severity="medium")
            )

        for m in _INTL_PHONE_RE.finditer(text):
            digits = re.sub(r"\D", "", m.group())
            if 8 <= len(digits) <= 15:
                matches.append(
                    make_match(
                        "pii_intl_phone", text, m.start(), m.end(), severity="medium"
                    )
                )

        for m in _PASSPORT_RE.finditer(text):
            matches.append(
                make_match(
                    "pii_passport", text, m.start(1), m.end(1), severity="critical"
                )
            )

        for m in _CARD_RE.finditer(text):
            if is_valid_luhn(m.group(1)):
                matches.append(
                    make_match(
                        "pii_credit_card",
                        text,
                        m.start(1),
                        m.end(1),
                        severity="critical",
                    )
                )

        return matches


__all__ = ["GlobalPiiClassifier", "is_valid_luhn"]
