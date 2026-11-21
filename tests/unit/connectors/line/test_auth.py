"""Unit tests for LINE connector auth and scope checks."""

from __future__ import annotations

import pytest

from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.line.auth import (
    MESSAGING_SCOPE,
    PROFILE_SCOPE,
    build_auth_headers,
    check_tool_scope,
    default_oauth_config,
    missing_upgrade_scopes,
)
from packages.contracts.common import new_ulid
from packages.contracts.connector import ConnectorAccount


def test_default_oauth_config_least_privilege() -> None:
    cfg = default_oauth_config()
    assert cfg.provider_id == "line"
    assert cfg.default_scopes == frozenset({PROFILE_SCOPE})


def test_build_auth_headers() -> None:
    assert build_auth_headers("line_tok") == {"Authorization": "Bearer line_tok"}
    with pytest.raises(ValueError, match="non-empty"):
        build_auth_headers("")


def test_scope_upgrade_error_on_missing_messaging_scope() -> None:
    acct = ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="line",
        scopes_granted=frozenset({PROFILE_SCOPE}),
    )
    check_tool_scope(acct, "line_get_profile")
    assert missing_upgrade_scopes(acct, {MESSAGING_SCOPE}) == frozenset(
        {MESSAGING_SCOPE}
    )
    with pytest.raises(ScopeInsufficientError):
        check_tool_scope(acct, "line_push_message")
