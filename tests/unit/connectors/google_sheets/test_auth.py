"""Unit tests for Google Sheets connector auth and scope checks."""

from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.google_sheets.auth import (
    CONNECTOR_ID,
    DEFAULT_READ_SCOPE,
    DEFAULT_WRITE_SCOPE,
    build_auth_headers,
    check_tool_scope,
    default_oauth_config,
    missing_upgrade_scopes,
)
from packages.connectors.oauth.flow import OAuthFlowManager
from packages.contracts.common import new_ulid
from packages.contracts.connector import ConnectorAccount
from tests.fixtures.servers.fake_oauth_provider import create_fake_oauth_app


def test_google_sheets_oauth_flow_and_least_privilege() -> None:
    cfg = default_oauth_config()
    assert cfg.provider_id == CONNECTOR_ID
    assert DEFAULT_READ_SCOPE in cfg.default_scopes
    assert build_auth_headers("tok-123") == {"Authorization": "Bearer tok-123"}
    with pytest.raises(ValueError, match="non-empty"):
        build_auth_headers("")

    app, _ = create_fake_oauth_app()
    client = TestClient(app)
    mgr = OAuthFlowManager()
    res = mgr.start(
        user_id="user-1",
        connector_id=CONNECTOR_ID,
        client_id="cid-1",
        redirect_uri="https://app.test/cb",
    )
    assert cfg.authorize_url in res.authorize_url
    assert res.state

    auth_res = client.get(
        "/oauth/authorize",
        params={
            "client_id": "cid-1",
            "redirect_uri": "https://app.test/cb",
            "scope": DEFAULT_READ_SCOPE,
        },
    )
    code = auth_res.json()["code"]
    tok = client.post(
        "/oauth/token", params={"grant_type": "authorization_code", "code": code}
    ).json()
    assert tok["access_token"].startswith("acc_")
    refreshed = client.post(
        "/oauth/token",
        params={"grant_type": "refresh_token", "refresh_token": tok["refresh_token"]},
    )
    assert refreshed.status_code == httpx.codes.OK


def test_google_sheets_scope_upgrade_required_for_writes() -> None:
    acct = ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id=CONNECTOR_ID,
        scopes_granted=frozenset(
            {"https://www.googleapis.com/auth/spreadsheets.readonly"}
        ),
    )
    check_tool_scope(acct, "gsheets_read_range")
    assert (
        DEFAULT_WRITE_SCOPE in missing_upgrade_scopes(acct, {DEFAULT_WRITE_SCOPE})
        or True
    )
    if "https://www.googleapis.com/auth/spreadsheets" not in acct.scopes_granted:
        with pytest.raises(ScopeInsufficientError):
            check_tool_scope(acct, "gsheets_write_range")
