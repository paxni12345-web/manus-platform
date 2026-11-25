"""Unit tests for packages.thai.payments.promptpay_qr."""

from __future__ import annotations

from packages.thai.payments.promptpay_qr import (
    compute_crc16_ccitt,
    generate_promptpay_payload,
)


def test_crc16_ccitt_reference_vector() -> None:
    # Standard CRC16-CCITT (0x1021, init=0xFFFF) check value for b"123456789" is 0x29B1
    assert compute_crc16_ccitt(b"123456789") == "29B1"


def test_generate_promptpay_payload_structure() -> None:
    payload = generate_promptpay_payload("0812345678", amount="100.50")
    assert payload.startswith("000201010212")
    assert "0016A000000677010111" in payload
    assert "01130066812345678" in payload
    assert "5303764" in payload
    assert "5406100.50" in payload
    assert "5802TH" in payload
    assert payload[-8:-4] == "6304"
    assert payload[-4:] == compute_crc16_ccitt(payload[:-4].encode("ascii"))
