"""EMVCo PromptPay QR payload parser and CRC16 verifier (never confirms payment)."""

from __future__ import annotations

from dataclasses import dataclass

from packages.thai.payments.promptpay_qr import PROMPTPAY_AID, compute_crc16_ccitt


@dataclass(frozen=True, slots=True)
class PromptPayVerification:
    """Structural and CRC16 verification result for a PromptPay QR payload."""

    valid: bool
    reason: str | None = None
    country_code: str = ""
    currency_code: str = ""
    amount: str | None = None
    target_type: str | None = None


def parse_emvco_tlv(payload: str) -> dict[str, str]:
    """Parse an EMVCo TLV string into a tag -> value mapping."""
    tags: dict[str, str] = {}
    idx = 0
    n = len(payload)
    while idx < n:
        if idx + 4 > n:
            raise ValueError("Truncated TLV header")
        tag = payload[idx : idx + 2]
        length_str = payload[idx + 2 : idx + 4]
        if not length_str.isdigit():
            raise ValueError(f"Invalid TLV length for tag {tag!r}")
        length = int(length_str)
        val_start = idx + 4
        val_end = val_start + length
        if val_end > n:
            raise ValueError(f"Truncated TLV value for tag {tag!r}")
        tags[tag] = payload[val_start:val_end]
        idx = val_end
    return tags


def verify_promptpay_payload(payload: str) -> PromptPayVerification:
    """Verify EMVCo structure, PromptPay AID, THB/TH tags, and CRC16-CCITT."""
    text = payload.strip()
    if len(text) < 12 or "6304" not in text:
        return PromptPayVerification(valid=False, reason="Missing CRC tag 6304")
    if not text[-8:].startswith("6304"):
        return PromptPayVerification(valid=False, reason="CRC tag 6304 must be last")

    expected_crc = compute_crc16_ccitt(text[:-4].encode("ascii"))
    actual_crc = text[-4:].upper()
    if actual_crc != expected_crc:
        return PromptPayVerification(
            valid=False,
            reason=f"CRC mismatch: expected {expected_crc}, got {actual_crc}",
        )

    try:
        tags = parse_emvco_tlv(text)
        if tags.get("00") != "01":
            return PromptPayVerification(valid=False, reason="Invalid payload format")
        if tags.get("53") != "764":
            return PromptPayVerification(
                valid=False, reason="Currency must be 764 (THB)"
            )
        if tags.get("58") != "TH":
            return PromptPayVerification(valid=False, reason="Country code must be TH")
        merchant = parse_emvco_tlv(tags.get("29", ""))
    except ValueError as exc:
        return PromptPayVerification(valid=False, reason=str(exc))

    if merchant.get("00") != PROMPTPAY_AID:
        return PromptPayVerification(valid=False, reason="Missing PromptPay AID")

    target_type: str | None = None
    if "01" in merchant:
        target_type = "mobile"
    elif "02" in merchant:
        target_type = "national_id"
    elif "03" in merchant:
        target_type = "ewallet"
    else:
        return PromptPayVerification(valid=False, reason="Missing PromptPay target")

    return PromptPayVerification(
        valid=True,
        country_code="TH",
        currency_code="764",
        amount=tags.get("54"),
        target_type=target_type,
    )


__all__ = [
    "PromptPayVerification",
    "parse_emvco_tlv",
    "verify_promptpay_payload",
]
