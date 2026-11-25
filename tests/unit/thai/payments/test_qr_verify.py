"""Unit tests for packages.thai.payments.qr_verify."""

from __future__ import annotations

from packages.thai.payments.promptpay_qr import generate_promptpay_payload
from packages.thai.payments.qr_verify import verify_promptpay_payload


def test_verify_promptpay_payload_accepts_valid_and_rejects_bad_crc() -> None:
    payload = generate_promptpay_payload("0812345678", amount=250)
    ok = verify_promptpay_payload(payload)
    assert ok.valid is True
    assert ok.country_code == "TH"
    assert ok.currency_code == "764"
    assert ok.amount == "250.00"
    assert ok.target_type == "mobile"

    tampered = payload[:-1] + ("0" if payload[-1] != "0" else "1")
    bad = verify_promptpay_payload(tampered)
    assert bad.valid is False
    assert bad.reason is not None and "CRC mismatch" in bad.reason
