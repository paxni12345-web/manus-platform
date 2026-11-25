"""Google Sheets OAuth2 configuration and least-privilege scope enforcement."""

from __future__ import annotations

from typing import Final

from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.oauth.providers import OAuthProviderConfig, get_oauth_provider
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.connector import ConnectorAccount

CONNECTOR_ID: Final[str] = "google_sheets"
DEFAULT_READ_SCOPE: Final[str] = "https://www.googleapis.com/auth/spreadsheets.readonly"
DEFAULT_WRITE_SCOPE: Final[str] = "https://www.googleapis.com/auth/spreadsheets"
ALL_SCOPES: Final[frozenset[str]] = frozenset(
    {
        "https://www.googleapis.com/auth/spreadsheets.readonly",
        "https://www.googleapis.com/auth/spreadsheets",
    }
)


def default_oauth_config() -> OAuthProviderConfig:
    """Return least-privilege OAuth2 provider config for Google Sheets."""
    return get_oauth_provider(CONNECTOR_ID)


def build_auth_headers(access_token: str) -> dict[str, str]:
    """Build Bearer authorization headers for Google Sheets API requests."""
    token = access_token.strip()
    if not token:
        raise ValueError("Google Sheets access_token must be non-empty")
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
    """Verify account holds scopes required for `tool_name`."""
    perm = CONNECTOR_TOOL_PERMISSIONS[tool_name]
    require_scopes(account, perm.required_scopes)


def missing_upgrade_scopes(
    account: ConnectorAccount,
    target_scopes: frozenset[str] | set[str],
) -> frozenset[str]:
    """Return missing scopes needed to upgrade account for writes."""
    return frozenset(target_scopes) - account.scopes_granted


__all__ = [
    "ALL_SCOPES",
    "CONNECTOR_ID",
    "DEFAULT_READ_SCOPE",
    "DEFAULT_WRITE_SCOPE",
    "build_auth_headers",
    "check_tool_scope",
    "default_oauth_config",
    "missing_upgrade_scopes",
    "require_scopes",
]
