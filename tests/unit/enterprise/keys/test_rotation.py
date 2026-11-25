"""Unit tests for non-disruptive BYOK key rotation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.contracts.enterprise import KeyConfig
from packages.enterprise.keys import AwsKmsProvider, KeyRotationManager


def test_old_ciphertext_remains_readable_after_rotation() -> None:
    provider = AwsKmsProvider()
    mgr = KeyRotationManager(provider)
    cfg = KeyConfig(
        org_id="org-1",
        provider="aws_kms",
        key_ref="arn:aws:kms:us-east-1:111122223333:key/abc",
    )

    dek_old = b"old-data-encryption-key-32bytes!"
    wrapped_old = provider.wrap_key(cfg.key_ref, dek_old)

    t1 = datetime(2026, 1, 1, tzinfo=UTC)
    rotated_cfg, record = mgr.rotate(cfg, now=t1)
    assert rotated_cfg.state == "active"
    assert rotated_cfg.rotated_at == t1
    assert record.new_version == 2

    dek_new = b"new-data-encryption-key-32bytes!"
    wrapped_new = provider.wrap_key(cfg.key_ref, dek_new)
    assert wrapped_new.version == 2

    assert provider.unwrap_key(wrapped_old) == dek_old
    assert provider.unwrap_key(wrapped_new) == dek_new


def test_rotation_due_check() -> None:
    provider = AwsKmsProvider()
    mgr = KeyRotationManager(provider)
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    cfg = KeyConfig(org_id="org-1", provider="aws_kms", key_ref="k1", rotated_at=t0)
    assert (
        mgr.is_rotation_due(cfg, max_age_days=90, now=t0 + timedelta(days=30)) is False
    )
    assert (
        mgr.is_rotation_due(cfg, max_age_days=90, now=t0 + timedelta(days=91)) is True
    )
