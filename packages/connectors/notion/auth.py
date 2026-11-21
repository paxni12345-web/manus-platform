"""Notion least-privilege OAuth2 config and scope enforcement.

Callers: NotionClient and NotionConnector.
Constraints: Uses get_oauth_provider('notion'); enforces least-privilege scopes.
"""

from __future__ import annotations

from typing import Final

from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.oauth.providers import OAuthProviderConfig, get_oauth_provider
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.connector import ConnectorAccount

CONNECTOR_ID: Final[str] = "notion"
NOTION_VERSION: Final[str] = "2022-06-28"
READ_CONTENT_SCOPE: Final[str] = "read_content"
INSERT_CONTENT_SCOPE: Final[str] = "insert_content"
UPDATE_CONTENT_SCOPE: Final[str] = "update_content"

ALL_NOTION_SCOPES: Final[frozenset[str]] = frozenset(
    {READ_CONTENT_SCOPE, INSERT_CONTENT_SCOPE, UPDATE_CONTENT_SCOPE}
)


def default_oauth_config() -> OAuthProviderConfig:
    """Return least-privilege OAuth2 provider config for Notion."""
    return get_oauth_provider(CONNECTOR_ID)


def build_auth_headers(access_token: str) -> dict[str, str]:
    """Build Bearer authorization headers for Notion API requests."""
    token = access_token.strip()
    if not token:
        raise ValueError("Notion access_token must be non-empty")
    return {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_VERSION,
    }


def require_scopes(
    account: ConnectorAccount,
    required_scopes: frozenset[str] | set[str],
) -> None:
    """Ensure account has all required scopes, or raise ScopeInsufficientError."""
    missing = frozenset(required_scopes) - account.scopes_granted
    if missing:
        raise ScopeInsufficientError(CONNECTOR_ID, missing)


def check_tool_scope(account: ConnectorAccount, tool_name: str) -> None:
    """Verify account has scopes required for the given Notion tool."""
    perm = CONNECTOR_TOOL_PERMISSIONS[tool_name]
    require_scopes(account, perm.required_scopes)


def missing_upgrade_scopes(
    account: ConnectorAccount,
    target_scopes: frozenset[str] | set[str],
) -> frozenset[str]:
    """Return scopes needed to upgrade an account for Notion write operations."""
    return frozenset(target_scopes) - account.scopes_granted


__all__ = [
    "ALL_NOTION_SCOPES",
    "CONNECTOR_ID",
    "INSERT_CONTENT_SCOPE",
    "NOTION_VERSION",
    "READ_CONTENT_SCOPE",
    "UPDATE_CONTENT_SCOPE",
    "build_auth_headers",
    "check_tool_scope",
    "default_oauth_config",
    "missing_upgrade_scopes",
    "require_scopes",
]
