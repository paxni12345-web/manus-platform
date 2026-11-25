"""Unit tests for Thai PII classifier."""

from __future__ import annotations

from packages.enterprise.dlp.classifiers.pii_th import (
    ThaiPiiClassifier,
    is_valid_thai_national_id,
)


def _make_thai_id(prefix12: str) -> str:
    total = sum(int(prefix12[i]) * (13 - i) for i in range(12))
    check = (11 - (total % 11)) % 10
    return f"{prefix12}{check}"


def test_thai_national_id_checksum_rejects_invalid() -> None:
    valid_id = _make_thai_id("110070234567")
    invalid_digit = str((int(valid_id[-1]) + 1) % 10)
    invalid_id = valid_id[:-1] + invalid_digit

    assert is_valid_thai_national_id(valid_id)
    assert not is_valid_thai_national_id(invalid_id)

    clf = ThaiPiiClassifier()
    findings = clf.classify(f"valid={valid_id} invalid={invalid_id}")
    id_findings = [f for f in findings if f.category == "pii_th_national_id"]
    assert len(id_findings) == 1
    assert valid_id not in id_findings[0].redacted_preview


def test_thai_phone_bank_and_address_detection() -> None:
    clf = ThaiPiiClassifier()
    text = "โทร 081-234-5678 พร้อมเพย์ 0812345678 ที่อยู่ แขวงสีลม เขตบางรัก กรุงเทพมหานคร 10500"
    categories = {f.category for f in clf.classify(text)}
    assert "pii_th_phone" in categories
    assert "pii_th_bank_account" in categories
    assert "pii_th_address" in categories
