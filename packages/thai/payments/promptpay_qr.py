"""PromptPay EMVCo TLV QR payload generator (display/confirm only, no payment).

Constraints: Implements EMVCo Merchant-Presented QR with CRC16-CCITT (0x1021, 0xFFFF).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Final, Literal

PromptPayTargetKind = Literal["mobile", "national_id", "ewallet"]

PROMPTPAY_AID: Final[str] = "A000000677010111"


def _tlv(tag: str, value: str) -> str:
    return f"{tag}{len(value):02d}{value}"


def compute_crc16_ccitt(data: bytes) -> str:
    """Compute CRC16-CCITT (poly=0x1021, init=0xFFFF) as 4-char uppercase hex."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return f"{crc:04X}"


def _format_target(target: str) -> tuple[str, str]:
    digits = "".join(ch for ch in target if ch.isdigit())
    if len(digits) == 10 and digits.startswith("0"):
        return "01", f"0066{digits[1:]}"
    if len(digits) == 12 and digits.startswith("66"):
        return "01", f"00{digits}"
    if len(digits) == 13:
        return "02", digits
    if len(digits) == 15:
        return "03", digits
    raise ValueError(
        "PromptPay target must be a 10-digit mobile, 13-digit ID, or 15-digit wallet"
    )


def generate_promptpay_payload(
    target: str,
    *,
    amount: Decimal | str | float | int | None = None,
) -> str:
    """Build a valid EMVCo PromptPay QR payload string with CRC16-CCITT."""
    subtag, formatted_target = _format_target(target)
    merchant_info = _tlv("00", PROMPTPAY_AID) + _tlv(subtag, formatted_target)

    has_amount = amount is not None
    parts: list[str] = [
        _tlv("00", "01"),
        _tlv("01", "12" if has_amount else "11"),
        _tlv("29", merchant_info),
        _tlv("53", "764"),
    ]
    if amount is not None:
        dec = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if not dec.is_finite() or dec <= Decimal("0.00"):
            raise ValueError("PromptPay amount must be positive")
        parts.append(_tlv("54", f"{dec:.2f}"))

    parts.append(_tlv("58", "TH"))
    body = "".join(parts) + "6304"
    crc = compute_crc16_ccitt(body.encode("ascii"))
    return f"{body}{crc}"


__all__ = [
    "PROMPTPAY_AID",
    "PromptPayTargetKind",
    "compute_crc16_ccitt",
    "generate_promptpay_payload",
]
