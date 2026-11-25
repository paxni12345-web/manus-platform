"""Unit tests for crypto-shredding key revocation with confirmation and grace period."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.contracts.enterprise import KeyConfig
from packages.enterprise.keys import (
    GcpKmsProvider,
    KeyRevocationManager,
    KeyRevokedError,
    RevocationConfirmationError,
)


def test_revocation_requires_confirmation_and_grace_period() -> None:
    provider = GcpKmsProvider()
    mgr = KeyRevocationManager(provider)
    cfg = KeyConfig(org_id="org-1", provider="gcp_kms", key_ref="gcp/key-1")
    wrapped = provider.wrap_key(cfg.key_ref, b"secret-dek-material")

    t0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    pending_cfg, plan = mgr.initiate_revocation(
        cfg, "CONFIRM-SHRED-ORG1", grace_period_seconds=3600, now=t0
    )
    assert pending_cfg.state == "pending_revoke"
    assert "crypto-shred" in plan.warning

    with pytest.raises(RevocationConfirmationError, match="Invalid"):
        mgr.finalize_revocation(pending_cfg, "WRONG-TOKEN", now=t0 + timedelta(hours=2))

    with pytest.raises(RevocationConfirmationError, match="Grace period"):
        mgr.finalize_revocation(
            pending_cfg, "CONFIRM-SHRED-ORG1", now=t0 + timedelta(minutes=10)
        )

    revoked_cfg = mgr.finalize_revocation(
        pending_cfg, "CONFIRM-SHRED-ORG1", now=t0 + timedelta(hours=2)
    )
    assert revoked_cfg.state == "revoked"
    with pytest.raises(KeyRevokedError):
        provider.unwrap_key(wrapped)
