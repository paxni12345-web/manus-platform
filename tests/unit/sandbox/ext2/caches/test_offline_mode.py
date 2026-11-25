"""Tests for air-gapped offline sandbox mode."""

from __future__ import annotations

import pytest

from packages.sandbox.ext2.caches.offline_mode import (
    OfflineModeConfig,
    OfflineNetworkViolationError,
    OfflineSandboxSession,
)


def test_offline_mode_has_zero_egress_routes() -> None:
    session = OfflineSandboxSession(
        sandbox_id="sbx-secret",
        config=OfflineModeConfig(
            preinstalled_packages=frozenset({"numpy", "pandas"}),
        ),
    )

    assert session.active_egress_routes() == ()
    assert session.has_package("numpy") is True
    assert session.has_package("requests") is False

    # Loopback is permitted; any external destination is blocked.
    session.attempt_connect("127.0.0.1")
    with pytest.raises(OfflineNetworkViolationError):
        session.attempt_connect("8.8.8.8")
    with pytest.raises(OfflineNetworkViolationError):
        session.attempt_connect("api.openai.com")
    assert session.blocked_attempts == ["8.8.8.8", "api.openai.com"]
