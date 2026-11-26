"""Integration test: BYOK key wrap/unwrap, non-disruptive rotation, and revocation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.contracts.enterprise import KeyConfig
from packages.enterprise.keys.provider_base import (
    KeyRevokedError,
    OfflineAeadKeyProvider,
)
from packages.enterprise.keys.revocation import (
    KeyRevocationManager,
    RevocationConfirmationError,
)
from packages.enterprise.keys.rotation import KeyRotationManager


@pytest.mark.integration
def test_byok_rotate_preserves_old_reads_and_revoke_crypto_shreds() -> None:
    provider = OfflineAeadKeyProvider("aws_kms")
    cfg = KeyConfig(org_id="org-byok", provider="aws_kms", key_ref="arn:aws:kms:key-1")

    dek_v1 = b"0123456789abcdef0123456789abcdef"
    wrapped_v1 = provider.wrap_key(cfg.key_ref, dek_v1)
    assert wrapped_v1.version == 1

    # Rotate key: new wraps use v2 while v1 ciphertexts remain readable
    rotator = KeyRotationManager(provider)
    t0 = datetime(2026, 11, 26, 10, 0, tzinfo=UTC)
    rotated_cfg, rot_rec = rotator.rotate(cfg, now=t0)
    assert rot_rec.new_version == 2
    assert rotated_cfg.state == "active"
    assert provider.unwrap_key(wrapped_v1) == dek_v1

    dek_v2 = b"fedcba9876543210fedcba9876543210"
    wrapped_v2 = provider.wrap_key(cfg.key_ref, dek_v2)
    assert wrapped_v2.version == 2
    assert provider.unwrap_key(wrapped_v2) == dek_v2

    # Two-step revocation with grace period
    revoker = KeyRevocationManager(provider)
    token = "confirm-shred-org-byok"
    pending_cfg, plan = revoker.initiate_revocation(
        rotated_cfg, token, grace_period_seconds=600, now=t0
    )
    assert pending_cfg.state == "pending_revoke"
    assert "WARNING:" in plan.warning

    with pytest.raises(RevocationConfirmationError, match="Grace period"):
        revoker.finalize_revocation(pending_cfg, token, now=t0 + timedelta(seconds=60))

    revoked_cfg = revoker.finalize_revocation(
        pending_cfg, token, now=t0 + timedelta(seconds=601)
    )
    assert revoked_cfg.state == "revoked"

    with pytest.raises(KeyRevokedError):
        provider.unwrap_key(wrapped_v1)
    with pytest.raises(KeyRevokedError):
        provider.wrap_key(cfg.key_ref, dek_v1)
