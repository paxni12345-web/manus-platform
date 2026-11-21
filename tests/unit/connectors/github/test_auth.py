"""Unit tests for GitHub connector auth and scope checks."""

from __future__ import annotations

import pytest

from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.github.auth import (
    READ_USER_SCOPE,
    REPO_SCOPE,
    build_auth_headers,
    check_tool_scope,
    default_oauth_config,
    missing_upgrade_scopes,
)
from packages.contracts.common import new_ulid
from packages.contracts.connector import ConnectorAccount


def test_default_oauth_config() -> None:
    cfg = default_oauth_config()
    assert cfg.provider_id == "github"
    assert REPO_SCOPE in cfg.default_scopes


def test_build_auth_headers() -> None:
    headers = build_auth_headers("ghp_123")
    assert headers["Authorization"] == "Bearer ghp_123"
    with pytest.raises(ValueError, match="non-empty"):
        build_auth_headers("")


def test_scope_upgrade_error_on_missing_repo_scope() -> None:
    acct = ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="github",
        scopes_granted=frozenset({READ_USER_SCOPE}),
    )
    assert missing_upgrade_scopes(acct, {REPO_SCOPE}) == frozenset({REPO_SCOPE})
    with pytest.raises(ScopeInsufficientError):
        check_tool_scope(acct, "gh_create_pr")
