"""Unit tests for Notion connector auth and scope checks."""

from __future__ import annotations

import pytest

from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.notion.auth import (
    INSERT_CONTENT_SCOPE,
    NOTION_VERSION,
    READ_CONTENT_SCOPE,
    build_auth_headers,
    check_tool_scope,
    default_oauth_config,
    missing_upgrade_scopes,
)
from packages.contracts.common import new_ulid
from packages.contracts.connector import ConnectorAccount


def test_default_oauth_config_least_privilege() -> None:
    cfg = default_oauth_config()
    assert cfg.provider_id == "notion"
    assert cfg.default_scopes == frozenset({READ_CONTENT_SCOPE})


def test_build_auth_headers() -> None:
    headers = build_auth_headers("secret_123")
    assert headers == {
        "Authorization": "Bearer secret_123",
        "Notion-Version": NOTION_VERSION,
    }
    with pytest.raises(ValueError, match="non-empty"):
        build_auth_headers("")


def test_scope_upgrade_error_on_missing_write_scope() -> None:
    acct = ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="notion",
        scopes_granted=frozenset({READ_CONTENT_SCOPE}),
    )
    check_tool_scope(acct, "notion_read_page")
    assert missing_upgrade_scopes(acct, {INSERT_CONTENT_SCOPE}) == frozenset(
        {INSERT_CONTENT_SCOPE}
    )
    with pytest.raises(ScopeInsufficientError):
        check_tool_scope(acct, "notion_create_page")
