"""Unit tests for key provider health monitor and fail-closed behavior."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.contracts.enterprise import KeyConfig
from packages.enterprise.keys import (
    KeyHealthMonitor,
    KeyUnavailableError,
    VaultTransitProvider,
)


def test_provider_outage_fails_closed_never_bypasses() -> None:
    provider = VaultTransitProvider()
    monitor = KeyHealthMonitor(provider, expiry_warning_days=14)
    cfg = KeyConfig(org_id="org-1", provider="vault_transit", key_ref="transit/org1")

    assert monitor.require_healthy_encryption(cfg).healthy is True

    provider.set_available(False)
    status = monitor.check_health(cfg)
    assert status.healthy is False
    with pytest.raises(KeyUnavailableError, match="Fail-closed"):
        monitor.require_healthy_encryption(cfg)


def test_expiry_warning_and_permission_loss() -> None:
    provider = VaultTransitProvider()
    monitor = KeyHealthMonitor(provider, expiry_warning_days=14)
    cfg = KeyConfig(org_id="org-1", provider="vault_transit", key_ref="transit/org1")
    now = datetime(2026, 6, 1, tzinfo=UTC)
    provider.set_expiry(cfg.key_ref, now + timedelta(days=5))

    status = monitor.check_health(cfg, now=now)
    assert status.healthy is True
    assert status.expiring_soon is True
    assert status.days_until_expiry == 5

    provider.set_permission(cfg.key_ref, False)
    with pytest.raises(KeyUnavailableError):
        monitor.require_healthy_encryption(cfg, now=now)
