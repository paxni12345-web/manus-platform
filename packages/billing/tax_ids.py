"""Encrypted/tokenized customer tax ID validation and masking helpers.

Callers: TaxEngine, ETaxInvoiceService, and billing profile endpoints.
Constraints: NEVER log or expose raw tax IDs in __repr__, __str__, or error messages.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass

from packages.contracts.errors import AppError, ErrorCode

_TH_TAX_ID_RE = re.compile(r"^\d{13}$")
_US_EIN_RE = re.compile(r"^\d{2}-\d{7}$")
_EU_VAT_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{8,12}$")


def validate_thai_tax_id(raw_tax_id: str) -> bool:
    """Validate a 13-digit Thai Tax ID / National ID using mod-11 check digit."""
    cleaned = raw_tax_id.strip()
    if not _TH_TAX_ID_RE.match(cleaned):
        return False
    digits = [int(ch) for ch in cleaned]
    weighted_sum = sum(digits[i] * (13 - i) for i in range(12))
    check_digit = (11 - (weighted_sum % 11)) % 10
    return digits[12] == check_digit


def validate_tax_id_format(country_code: str, raw_tax_id: str) -> bool:
    """Validate tax ID syntax for supported countries."""
    code = country_code.strip().upper()
    cleaned = raw_tax_id.strip().upper()
    if code == "TH":
        return validate_thai_tax_id(cleaned)
    if code == "US":
        return bool(_US_EIN_RE.match(cleaned))
    if len(code) == 2 and _EU_VAT_RE.match(cleaned):
        return True
    return len(cleaned) >= 6


def mask_tax_id(raw_tax_id: str) -> str:
    """Return a masked representation keeping only the last 4 characters."""
    cleaned = raw_tax_id.strip()
    if len(cleaned) <= 4:
        return "*" * len(cleaned)
    return "*" * (len(cleaned) - 4) + cleaned[-4:]


def _derive_keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    blocks = bytearray()
    counter = 0
    while len(blocks) < length:
        msg = nonce + counter.to_bytes(4, "big")
        blocks.extend(hmac.new(key, msg, hashlib.sha256).digest())
        counter += 1
    return bytes(blocks[:length])


@dataclass(frozen=True, slots=True)
class StoredTaxId:
    """Tokenized and encrypted tax ID; raw value is never exposed via str/repr."""

    token: str
    country_code: str
    masked: str
    ciphertext: str

    def __repr__(self) -> str:
        return (
            f"StoredTaxId(token={self.token!r}, country_code={self.country_code!r}, "
            f"masked={self.masked!r})"
        )

    def __str__(self) -> str:
        return f"{self.country_code}:{self.masked}"


class TaxIdVault:
    """Encrypts, tokenizes, and decrypts customer tax IDs without leaking raw values."""

    def __init__(self, master_key: bytes) -> None:
        if len(master_key) < 16:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "master_key must be at least 16 bytes"
            )
        self._enc_key = hashlib.sha256(b"enc:" + master_key).digest()
        self._mac_key = hashlib.sha256(b"mac:" + master_key).digest()

    def store(self, country_code: str, raw_tax_id: str) -> StoredTaxId:
        """Validate, mask, tokenize, and encrypt a raw tax ID."""
        code = country_code.strip().upper()
        cleaned = raw_tax_id.strip().upper()
        if not validate_tax_id_format(code, cleaned):
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"Invalid tax ID format for country {code}",
            )
        nonce = secrets.token_bytes(16)
        plaintext = cleaned.encode("utf-8")
        stream = _derive_keystream(self._enc_key, nonce, len(plaintext))
        cipher = bytes(a ^ b for a, b in zip(plaintext, stream, strict=True))
        tag = hmac.new(self._mac_key, nonce + cipher, hashlib.sha256).digest()
        payload = base64.urlsafe_b64encode(nonce + tag + cipher).decode("ascii")
        token = hmac.new(
            self._mac_key, f"{code}:{cleaned}".encode(), hashlib.sha256
        ).hexdigest()[:24]
        return StoredTaxId(
            token=f"tid_{token}",
            country_code=code,
            masked=mask_tax_id(cleaned),
            ciphertext=payload,
        )

    def reveal(self, stored: StoredTaxId) -> str:
        """Decrypt a StoredTaxId for authorized e-Tax or compliance submission."""
        raw = base64.urlsafe_b64decode(stored.ciphertext.encode("ascii"))
        if len(raw) < 48:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Corrupted tax ID ciphertext")
        nonce, tag, cipher = raw[:16], raw[16:48], raw[48:]
        expected_tag = hmac.new(self._mac_key, nonce + cipher, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected_tag):
            raise AppError(ErrorCode.AUTH_FORBIDDEN, "Tax ID MAC verification failed")
        stream = _derive_keystream(self._enc_key, nonce, len(cipher))
        plaintext = bytes(a ^ b for a, b in zip(cipher, stream, strict=True))
        return plaintext.decode("utf-8")


__all__ = [
    "StoredTaxId",
    "TaxIdVault",
    "mask_tax_id",
    "validate_tax_id_format",
    "validate_thai_tax_id",
]
