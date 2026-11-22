"""Integration test: OAuth2 PKCE start -> callback state validation -> replay block."""

from __future__ import annotations

import pytest

from packages.connectors.errors import AuthRequiredError
from packages.connectors.oauth.flow import OAuthFlowManager


@pytest.mark.integration
def test_connector_oauth_pkce_flow_and_state_replay_rejection() -> None:
    mgr = OAuthFlowManager(ttl_seconds=600)
    res = mgr.start(
        user_id="user-1",
        connector_id="gmail",
        scopes=["https://www.googleapis.com/auth/gmail.readonly"],
        redirect_uri="https://app.example.com/oauth/callback",
        client_id="client-123",
    )
    assert "code_challenge=" in res.authorize_url
    assert res.state

    record = mgr.consume_state(state=res.state, user_id="user-1")
    assert record.connector_id == "gmail"

    with pytest.raises(AuthRequiredError):
        mgr.consume_state(state=res.state, user_id="user-1")
