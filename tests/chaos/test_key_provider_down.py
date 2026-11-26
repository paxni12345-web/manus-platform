"""Chaos test: KMS / key provider outage fails closed and recovers cleanly."""

from __future__ import annotations

import pytest

from packages.contracts.enterprise import KeyConfig
from packages.enterprise.keys.health import KeyHealthMonitor
from packages.enterprise.keys.provider_base import (
    KeyUnavailableError,
    OfflineAeadKeyProvider,
)


@pytest.mark.chaos
def test_key_provider_down_fails_closed_never_bypassing_encryption() -> None:
    """When KMS is down, wrap/unwrap and health checks fail closed."""
    provider = OfflineAeadKeyProvider("aws_kms")
    monitor = KeyHealthMonitor(provider)
    cfg = KeyConfig(
        org_id="org-byok",
        provider="aws_kms",
        key_ref="arn:aws:kms:ap-southeast-1:123:key/abc",
    )

    dek = b"\x11" * 32
    wrapped = provider.wrap_key(cfg.key_ref, dek)
    assert provider.unwrap_key(wrapped) == dek
    assert monitor.require_healthy_encryption(cfg).healthy is True

    provider.set_available(False)
    assert provider.is_healthy(cfg.key_ref) is False
    with pytest.raises(KeyUnavailableError):
        monitor.require_healthy_encryption(cfg)
    with pytest.raises(KeyUnavailableError):
        provider.wrap_key(cfg.key_ref, b"\x22" * 32)
    with pytest.raises(KeyUnavailableError):
        provider.unwrap_key(wrapped)

    provider.set_available(True)
    assert monitor.require_healthy_encryption(cfg).healthy is True
    assert provider.unwrap_key(wrapped) == dek
