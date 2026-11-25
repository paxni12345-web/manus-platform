"""Unit tests for global PII classifier."""

from __future__ import annotations

from packages.enterprise.dlp.classifiers.pii_global import (
    GlobalPiiClassifier,
    is_valid_luhn,
)


def _make_luhn(prefix15: str) -> str:
    for d in range(10):
        cand = prefix15 + str(d)
        if is_valid_luhn(cand):
            return cand
    raise AssertionError("unreachable")


def test_luhn_rejects_invalid_card_number() -> None:
    valid_card = _make_luhn("411111111111111")
    invalid_card = valid_card[:-1] + str((int(valid_card[-1]) + 1) % 10)

    assert is_valid_luhn(valid_card)
    assert not is_valid_luhn(invalid_card)

    clf = GlobalPiiClassifier()
    findings = clf.classify(f"card1={valid_card} card2={invalid_card}")
    cards = [f for f in findings if f.category == "pii_credit_card"]
    assert len(cards) == 1
    assert valid_card not in cards[0].redacted_preview


def test_email_intl_phone_and_passport() -> None:
    clf = GlobalPiiClassifier()
    text = "Email alice@example.com phone +1-415-555-0199 passport AB1234567"
    categories = {f.category for f in clf.classify(text)}
    assert categories == {"pii_email", "pii_intl_phone", "pii_passport"}
