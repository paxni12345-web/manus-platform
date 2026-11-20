"""Unit tests for `packages/security/pii_redactor.py`.

Verifies opt-in default (`enabled=False`), Thai/international phone patterns,
email masking, mod-11 Thai national IDs, and Luhn-valid credit cards.
"""

from __future__ import annotations

import pytest

from packages.security.pii_redactor import (
    CARD_REDACTED,
    EMAIL_REDACTED,
    PHONE_REDACTED,
    THAI_ID_REDACTED,
    PiiRedactor,
    redact_pii,
    redact_pii_structure,
)

pytestmark = [pytest.mark.unit, pytest.mark.security]


def test_pii_redactor_is_opt_in_by_default() -> None:
    """When enabled=False (default), logs pass through completely unmodified."""
    sample = "Email alice@example.com phone +66 81-234-5678 ID 1-1001-00000-01-8"
    assert redact_pii(sample) == sample
    assert PiiRedactor().redact_text(sample) == sample


def test_thai_and_international_pii_masked_when_enabled() -> None:
    """Emails, Thai IDs, Luhn cards, and Thai/international phones are masked."""
    text = (
        "ผู้ใช้ somchai.k@company.co.th โทร 081-234-5678, 02-123-4567, "
        "+66 89 999 0000, +1 (415) 555-2671 บัตร 1-1001-00000-01-8 "
        "การ์ด 4111-1111-1111-1111"
    )
    redacted = redact_pii(text, enabled=True)
    for sensitive in (
        "somchai.k@company.co.th",
        "081-234-5678",
        "02-123-4567",
        "+66 89 999 0000",
        "+1 (415) 555-2671",
        "1-1001-00000-01-8",
        "4111-1111-1111-1111",
    ):
        assert sensitive not in redacted

    assert EMAIL_REDACTED in redacted
    assert PHONE_REDACTED in redacted
    assert THAI_ID_REDACTED in redacted
    assert CARD_REDACTED in redacted


def test_non_luhn_numbers_and_nested_structures() -> None:
    """Invalid checksum timestamps remain unmasked while structured PII dicts scrub."""
    safe_log = "Timestamp 1700000000000 processed batch 123456789012"
    assert redact_pii(safe_log, enabled=True) == safe_log

    payload = {
        "user": "nattapon@example.th",
        "contacts": ["089-111-2222", {"card": "5500 0000 0000 0004"}],
        "count": 3,
    }
    clean = redact_pii_structure(payload, enabled=True)
    assert clean["user"] == EMAIL_REDACTED
    assert clean["contacts"][0] == PHONE_REDACTED
    assert clean["contacts"][1]["card"] == CARD_REDACTED
    assert clean["count"] == 3
