"""Unit tests for packages/skills/signing.py."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.skills.signing import (
    generate_ed25519_keypair,
    sign_skill_payload,
    verify_skill_signature,
)


def test_ed25519_sign_verify_and_reject_untrusted_key() -> None:
    priv, pub = generate_ed25519_keypair()
    payload = b"skill-bundle-digest"
    sig = sign_skill_payload(payload, priv)

    verify_skill_signature(payload, sig, "key-1", {"key-1": pub})

    with pytest.raises(AppError) as untrusted:
        verify_skill_signature(payload, sig, "unknown-key", {"key-1": pub})
    assert untrusted.value.code == ErrorCode.SKILL_SIGNATURE_INVALID

    with pytest.raises(AppError) as tampered:
        verify_skill_signature(b"tampered", sig, "key-1", {"key-1": pub})
    assert tampered.value.code == ErrorCode.SKILL_SIGNATURE_INVALID
