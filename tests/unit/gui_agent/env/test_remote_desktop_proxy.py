"""Unit tests for RemoteDesktopProxy short-lived token validation."""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.gui_agent.env.remote_desktop_proxy import (
    ProxyProtocol,
    RemoteDesktopProxy,
)


def test_expired_and_revoked_tokens_cannot_connect() -> None:
    proxy = RemoteDesktopProxy(default_ttl_seconds=60)
    now = utc_now()

    token = proxy.issue_token(
        "sess-1",
        protocol=ProxyProtocol.novnc,
        target_host="10.0.0.5",
        target_port=6080,
        ttl_seconds=30,
        now=now,
    )

    conn = proxy.connect(token.token, now=now + timedelta(seconds=10))
    assert conn.upstream_url == "novnc://10.0.0.5:6080"

    with pytest.raises(AppError) as exc_expired:
        proxy.connect(token.token, now=now + timedelta(seconds=45))
    assert exc_expired.value.code == ErrorCode.AUTH_TOKEN_EXPIRED

    token2 = proxy.issue_token("sess-1", now=now)
    assert proxy.revoke(token2.token) is True
    with pytest.raises(AppError) as exc_revoked:
        proxy.connect(token2.token, now=now)
    assert exc_revoked.value.code == ErrorCode.AUTH_UNAUTHORIZED
