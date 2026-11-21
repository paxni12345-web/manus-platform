"""Unit tests for `packages.connectors.oauth.flow`."""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.connectors.errors import AuthRequiredError
from packages.connectors.oauth.flow import OAuthFlowManager
from packages.contracts.common import utc_now


def test_oauth_flow_pkce_state_single_use_and_expiry() -> None:
    flow = OAuthFlowManager(ttl_seconds=600)
    now = utc_now()
    started = flow.start(
        user_id="usr-1",
        connector_id="gmail",
        client_id="cid",
        redirect_uri="https://app.example.com/cb",
        now=now,
    )
    assert "code_challenge=" in started.authorize_url

    # Wrong user rejected
    with pytest.raises(AuthRequiredError):
        flow.consume_state(state=started.state, user_id="usr-2", now=now)

    # Valid user consumes once
    started2 = flow.start(
        user_id="usr-1",
        connector_id="gmail",
        client_id="cid",
        redirect_uri="https://app.example.com/cb",
        now=now,
    )
    rec = flow.consume_state(state=started2.state, user_id="usr-1", now=now)
    assert rec.connector_id == "gmail"

    # Replay rejected
    with pytest.raises(AuthRequiredError):
        flow.consume_state(state=started2.state, user_id="usr-1", now=now)

    # Expired rejected
    started3 = flow.start(
        user_id="usr-1",
        connector_id="slack",
        client_id="cid",
        redirect_uri="https://app.example.com/cb",
        now=now,
    )
    with pytest.raises(AuthRequiredError):
        flow.consume_state(
            state=started3.state,
            user_id="usr-1",
            now=now + timedelta(minutes=11),
        )
