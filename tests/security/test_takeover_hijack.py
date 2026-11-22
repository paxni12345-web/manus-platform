"""Security test: takeover hijack prevention (cross-task/user/expired token)."""

from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

import pytest

from packages.sandbox.takeover_gateway import TakeoverGateway, TakeoverGatewayError


@pytest.mark.security
def test_takeover_gateway_rejects_cross_task_or_tampered_token() -> None:
    now = [1000.0]
    gw = TakeoverGateway(
        signing_secret="takeover-sec-123",
        default_ttl_s=60,
        _clock=lambda: now[0],
    )
    signed = gw.issue_ws_url(
        base_ws_url="wss://sandbox.example.com/vnc",
        task_id="task-A",
        owner_user_id="user-1",
    )
    qs = parse_qs(urlsplit(signed).query)
    exp = int(qs["exp"][0])
    sig = qs["sig"][0]

    with pytest.raises(TakeoverGatewayError):
        gw.verify_access(
            task_id="task-B",
            token_user_id="user-1",
            requesting_user_id="user-1",
            exp=exp,
            sig=sig,
        )

    with pytest.raises(TakeoverGatewayError):
        gw.verify_access(
            task_id="task-A",
            token_user_id="user-1",
            requesting_user_id="user-2",
            exp=exp,
            sig=sig,
        )

    now[0] = 1061.0
    with pytest.raises(TakeoverGatewayError):
        gw.verify_access(
            task_id="task-A",
            token_user_id="user-1",
            requesting_user_id="user-1",
            exp=exp,
            sig=sig,
        )
