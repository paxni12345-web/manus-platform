"""Unit tests for `packages/security/api_key_hashing.py`.

Ensures raw API keys are masked (`SecretStr`), never embedded in storage hashes,
respect DB column limits, and verify with constant-time `hmac.compare_digest`.
"""

from __future__ import annotations

import hmac
from unittest.mock import patch

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.security.api_key_hashing import (
    MAX_HASH_LENGTH,
    MAX_PREFIX_LENGTH,
    extract_api_key_prefix,
    generate_api_key,
    hash_api_key,
    verify_api_key,
)

pytestmark = [pytest.mark.unit, pytest.mark.security]


def test_generate_api_key_masks_plaintext_and_never_stores_raw_key(
    api_key_pepper: str,
) -> None:
    """Generated key hides plaintext in repr/dump and stores only HMAC digest."""
    gen = generate_api_key(pepper=api_key_pepper, tag="mnk")
    raw = gen.raw_key.get_secret_value()

    assert gen.prefix.startswith("mnk_")
    assert len(gen.prefix) <= MAX_PREFIX_LENGTH
    assert len(gen.key_hash) <= MAX_HASH_LENGTH
    assert gen.key_hash.startswith("hmac-sha256$")
    assert extract_api_key_prefix(raw) == gen.prefix

    # Raw secret is never present in hash, repr, str, or JSON serialization
    assert raw not in gen.key_hash
    assert raw.split(".", 1)[1] not in gen.key_hash
    assert raw not in repr(gen)
    assert raw not in str(gen)
    assert raw not in gen.model_dump_json()


def test_verify_api_key_checks_pepper_and_uses_compare_digest(
    api_key_pepper: str,
) -> None:
    """Verification requires matching raw key and pepper and uses compare_digest."""
    gen = generate_api_key(pepper=api_key_pepper)
    raw = gen.raw_key.get_secret_value()

    assert verify_api_key(raw, gen.key_hash, pepper=api_key_pepper) is True
    assert verify_api_key(raw + "tamper", gen.key_hash, pepper=api_key_pepper) is False
    assert (
        verify_api_key(raw, gen.key_hash, pepper="different-pepper-value-12345")
        is False
    )
    assert verify_api_key(raw, "bad-scheme$abcd", pepper=api_key_pepper) is False

    # Confirm constant-time comparison helper is invoked on valid & invalid schemes
    with patch.object(
        hmac,
        "compare_digest",
        wraps=hmac.compare_digest,
    ) as spy:
        assert verify_api_key(raw, gen.key_hash, pepper=api_key_pepper) is True
        assert verify_api_key(raw, "invalid-hash", pepper=api_key_pepper) is False
        assert spy.call_count == 2


def test_malformed_key_or_short_pepper_rejected() -> None:
    """Malformed raw keys raise AUTH_UNAUTHORIZED; weak peppers fail validation."""
    with pytest.raises(AppError) as exc_info:
        extract_api_key_prefix("no-dot-separator")
    assert exc_info.value.code == ErrorCode.AUTH_UNAUTHORIZED

    with pytest.raises(AppError) as exc_info:
        hash_api_key("mnk_123.secret_value_long_enough", pepper="too-short")
    assert exc_info.value.code == ErrorCode.VALIDATION_ERROR
