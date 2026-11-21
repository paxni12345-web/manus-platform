"""Unit tests for packages/sandbox/takeover_gateway.py."""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse

import pytest

from packages.sandbox.takeover_gateway import TakeoverGateway, TakeoverGatewayError


def test_takeover_gateway_issues_signed_url_and_blocks_other_user_or_expiry() -> None:
    """Verifies owner access, rejects other users, and rejects expired URLs."""
    now = [1000.0]
    gw = TakeoverGateway(
        signing_secret="s3cr3t", default_ttl_s=60, _clock=lambda: now[0]
    )
    url = gw.issue_ws_url(
        base_ws_url="wss://sandbox.test/takeover/ws",
        task_id="t-1",
        owner_user_id="user-1",
    )
    qs = parse_qs(urlparse(url).query)
    exp = int(qs["exp"][0])
    sig = qs["sig"][0]

    gw.verify_access(
        task_id="t-1",
        token_user_id="user-1",
        requesting_user_id="user-1",
        exp=exp,
        sig=sig,
    )

    with pytest.raises(TakeoverGatewayError):
        gw.verify_access(
            task_id="t-1",
            token_user_id="user-1",
            requesting_user_id="user-2",
            exp=exp,
            sig=sig,
        )

    now[0] = 2000.0
    with pytest.raises(TakeoverGatewayError):
        gw.verify_access(
            task_id="t-1",
            token_user_id="user-1",
            requesting_user_id="user-1",
            exp=exp,
            sig=sig,
        )
