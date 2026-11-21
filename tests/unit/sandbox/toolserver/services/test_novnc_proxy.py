"""Unit tests for packages/sandbox/toolserver/services/novnc_proxy.py."""

from __future__ import annotations

import pytest

from packages.sandbox.toolserver.services.novnc_proxy import (
    LoopbackOnlyError,
    NoVncConfig,
    NoVncProxy,
)


def test_novnc_proxy_enforces_loopback_only() -> None:
    """Rejects non-loopback bind addresses and starts cleanly on 127.0.0.1."""
    with pytest.raises(LoopbackOnlyError):
        NoVncConfig(listen_host="0.0.0.0")  # noqa: S104

    proxy = NoVncProxy(config=NoVncConfig(listen_host="127.0.0.1", listen_port=6081))
    url = proxy.start(dry_run=True)
    assert url == "ws://127.0.0.1:6081"
    assert proxy.is_running is True
    proxy.stop()
    assert proxy.is_running is False
