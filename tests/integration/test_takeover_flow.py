"""Integration test: browser takeover request -> signed token -> active -> release."""

from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

import pytest

from packages.contracts.takeover import TakeoverState, validate_takeover_transition
from packages.sandbox.takeover_gateway import TakeoverGateway


@pytest.mark.integration
def test_takeover_gateway_signed_url_and_state_transitions() -> None:
    gw = TakeoverGateway(signing_secret="test-takeover-secret", default_ttl_s=120)
    signed = gw.issue_ws_url(
        base_ws_url="wss://sandbox.example.com/vnc",
        task_id="task-1",
        owner_user_id="user-1",
    )
    qs = parse_qs(urlsplit(signed).query)
    assert "sig" in qs and "exp" in qs
    gw.verify_access(
        task_id="task-1",
        token_user_id="user-1",
        requesting_user_id="user-1",
        exp=int(qs["exp"][0]),
        sig=qs["sig"][0],
    )

    assert (
        validate_takeover_transition(TakeoverState.requested, TakeoverState.active)
        == TakeoverState.active
    )
    assert (
        validate_takeover_transition(TakeoverState.active, TakeoverState.released)
        == TakeoverState.released
    )
