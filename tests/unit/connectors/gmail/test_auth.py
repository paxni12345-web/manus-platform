"""Unit tests for Gmail connector auth and scope checks."""

from __future__ import annotations

import pytest

from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.gmail.auth import (
    READONLY_SCOPE,
    SEND_SCOPE,
    build_auth_headers,
    check_tool_scope,
    default_oauth_config,
    missing_upgrade_scopes,
)
from packages.contracts.common import new_ulid
from packages.contracts.connector import ConnectorAccount


def test_default_oauth_config_least_privilege() -> None:
    cfg = default_oauth_config()
    assert cfg.provider_id == "gmail"
    assert cfg.default_scopes == frozenset({READONLY_SCOPE})


def test_build_auth_headers() -> None:
    assert build_auth_headers("tok_123") == {"Authorization": "Bearer tok_123"}
    with pytest.raises(ValueError, match="non-empty"):
        build_auth_headers("   ")


def test_scope_upgrade_error_on_missing_write_scope() -> None:
    acct = ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="gmail",
        scopes_granted=frozenset({READONLY_SCOPE}),
    )
    check_tool_scope(acct, "gmail_search")
    assert missing_upgrade_scopes(acct, {SEND_SCOPE}) == frozenset({SEND_SCOPE})
    with pytest.raises(ScopeInsufficientError):
        check_tool_scope(acct, "gmail_send")
