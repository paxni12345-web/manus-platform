"""Unit tests for Slack connector auth and scope checks."""

from __future__ import annotations

import pytest

from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.slack.auth import (
    CHANNELS_READ_SCOPE,
    CHAT_WRITE_SCOPE,
    SEARCH_READ_SCOPE,
    build_auth_headers,
    check_tool_scope,
    default_oauth_config,
    missing_upgrade_scopes,
)
from packages.contracts.common import new_ulid
from packages.contracts.connector import ConnectorAccount


def test_default_oauth_config_least_privilege() -> None:
    cfg = default_oauth_config()
    assert cfg.provider_id == "slack"
    assert cfg.default_scopes == frozenset({CHANNELS_READ_SCOPE, SEARCH_READ_SCOPE})


def test_build_auth_headers() -> None:
    assert build_auth_headers("xoxb-123") == {"Authorization": "Bearer xoxb-123"}
    with pytest.raises(ValueError, match="non-empty"):
        build_auth_headers("")


def test_scope_upgrade_error_on_missing_write_scope() -> None:
    acct = ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="slack",
        scopes_granted=frozenset({CHANNELS_READ_SCOPE}),
    )
    check_tool_scope(acct, "slack_list_channels")
    assert missing_upgrade_scopes(acct, {CHAT_WRITE_SCOPE}) == frozenset(
        {CHAT_WRITE_SCOPE}
    )
    with pytest.raises(ScopeInsufficientError):
        check_tool_scope(acct, "slack_post_message")
