"""LINE least-privilege OAuth2 config and scope enforcement.

Callers: LineClient and LineConnector.
Constraints: Uses get_oauth_provider('line'); enforces least-privilege scopes.
"""

from __future__ import annotations

from typing import Final

from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.oauth.providers import OAuthProviderConfig, get_oauth_provider
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.connector import ConnectorAccount

CONNECTOR_ID: Final[str] = "line"
PROFILE_SCOPE: Final[str] = "profile"
MESSAGING_SCOPE: Final[str] = "messaging"

ALL_LINE_SCOPES: Final[frozenset[str]] = frozenset({PROFILE_SCOPE, MESSAGING_SCOPE})


def default_oauth_config() -> OAuthProviderConfig:
    """Return least-privilege OAuth2 provider config for LINE."""
    return get_oauth_provider(CONNECTOR_ID)


def build_auth_headers(access_token: str) -> dict[str, str]:
    """Build Bearer authorization headers for LINE Messaging API requests."""
    token = access_token.strip()
    if not token:
        raise ValueError("LINE access_token must be non-empty")
    return {"Authorization": f"Bearer {token}"}


def require_scopes(
    account: ConnectorAccount,
    required_scopes: frozenset[str] | set[str],
) -> None:
    """Ensure account has all required scopes, or raise ScopeInsufficientError."""
    missing = frozenset(required_scopes) - account.scopes_granted
    if missing:
        raise ScopeInsufficientError(CONNECTOR_ID, missing)


def check_tool_scope(account: ConnectorAccount, tool_name: str) -> None:
    """Verify account has scopes required for the given LINE tool."""
    perm = CONNECTOR_TOOL_PERMISSIONS[tool_name]
    require_scopes(account, perm.required_scopes)


def missing_upgrade_scopes(
    account: ConnectorAccount,
    target_scopes: frozenset[str] | set[str],
) -> frozenset[str]:
    """Return scopes needed to upgrade an account for LINE messaging operations."""
    return frozenset(target_scopes) - account.scopes_granted


__all__ = [
    "ALL_LINE_SCOPES",
    "CONNECTOR_ID",
    "MESSAGING_SCOPE",
    "PROFILE_SCOPE",
    "build_auth_headers",
    "check_tool_scope",
    "default_oauth_config",
    "missing_upgrade_scopes",
    "require_scopes",
]
