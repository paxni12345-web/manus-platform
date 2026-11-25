"""Thai PII classifier: National ID (checksum), phone, bank/PromptPay, address."""

from __future__ import annotations

import re

from packages.enterprise.dlp.classifiers import ClassifierMatch, make_match

_THAI_ID_RE = re.compile(r"(?<!\d)([1-8](?:[-\s]?\d){12})(?!\d)")
_THAI_PHONE_RE = re.compile(r"(?<!\d)(?:\+66|0)[-\s]?[23456789](?:[-\s]?\d){7,8}(?!\d)")
_BANK_CONTEXT_RE = re.compile(
    r"(?:promptpay|พร้อมเพย์|บัญชี|เลขที่บัญชี|kbank|scb|bbl|ktb|bay|ttb|gsb)"
    r"[\s:=#-]{0,20}(\d(?:[-\s]?\d){9,14})(?!\d)",
    re.IGNORECASE,
)
_THAI_ADDR_RE = re.compile(
    r"(?:แขวง|ตำบล|ต\.|เขต|อำเภอ|อ\.|จังหวัด|จ\.|กรุงเทพมหานคร|กทม\.?)"
    r"[^\n]{2,80}?(?:\b[1-9]\d{4}\b)",
)


def is_valid_thai_national_id(digits: str) -> bool:
    """Validate a 13-digit Thai National ID using the official mod-11 checksum."""
    cleaned = re.sub(r"\D", "", digits)
    if len(cleaned) != 13 or cleaned[0] in {"0", "9"}:
        return False
    total = sum(int(cleaned[i]) * (13 - i) for i in range(12))
    check_digit = (11 - (total % 11)) % 10
    return check_digit == int(cleaned[12])


class ThaiPiiClassifier:
    """Detects Thai PII with checksum validation to minimize false positives."""

    def classify(self, text: str) -> list[ClassifierMatch]:
        """Scan text for Thai National IDs, phones, bank/PromptPay, and addresses."""
        matches: list[ClassifierMatch] = []
        seen_spans: set[tuple[int, int]] = set()

        for m in _THAI_ID_RE.finditer(text):
            if is_valid_thai_national_id(m.group(1)):
                span = (m.start(1), m.end(1))
                seen_spans.add(span)
                matches.append(
                    make_match("pii_th_national_id", text, *span, severity="critical")
                )

        for m in _BANK_CONTEXT_RE.finditer(text):
            span = (m.start(1), m.end(1))
            if span not in seen_spans:
                seen_spans.add(span)
                matches.append(
                    make_match("pii_th_bank_account", text, *span, severity="high")
                )

        for m in _THAI_PHONE_RE.finditer(text):
            span = (m.start(), m.end())
            if any(s <= span[0] and span[1] <= e for s, e in seen_spans):
                continue
            digits = re.sub(r"\D", "", m.group())
            if digits.startswith("66"):
                digits = "0" + digits[2:]
            if len(digits) in {9, 10} and digits.startswith("0"):
                matches.append(
                    make_match("pii_th_phone", text, *span, severity="medium")
                )

        for m in _THAI_ADDR_RE.finditer(text):
            matches.append(
                make_match(
                    "pii_th_address", text, m.start(), m.end(), severity="medium"
                )
            )

        return matches


__all__ = ["ThaiPiiClassifier", "is_valid_thai_national_id"]
