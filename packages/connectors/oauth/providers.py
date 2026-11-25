"""OAuth2 provider endpoint and default scope registry.

Callers: OAuthFlowManager, TokenRefresher, and individual connector auth modules.
Constraints: Raises ValueError on unknown provider_id; credentials via secrets/args.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class OAuthProviderConfig:
    """OAuth2 authorization and token endpoint metadata for a SaaS provider."""

    provider_id: str
    authorize_url: str
    token_url: str
    default_scopes: frozenset[str]
    supports_pkce: bool = True


_PROVIDERS: Final[dict[str, OAuthProviderConfig]] = {
    "gmail": OAuthProviderConfig(
        provider_id="gmail",
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        token_url="https://oauth2.googleapis.com/token",  # noqa: S106
        default_scopes=frozenset({"https://www.googleapis.com/auth/gmail.readonly"}),
    ),
    "google_calendar": OAuthProviderConfig(
        provider_id="google_calendar",
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        token_url="https://oauth2.googleapis.com/token",  # noqa: S106
        default_scopes=frozenset({"https://www.googleapis.com/auth/calendar.readonly"}),
    ),
    "google_drive": OAuthProviderConfig(
        provider_id="google_drive",
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        token_url="https://oauth2.googleapis.com/token",  # noqa: S106
        default_scopes=frozenset({"https://www.googleapis.com/auth/drive.readonly"}),
    ),
    "slack": OAuthProviderConfig(
        provider_id="slack",
        authorize_url="https://slack.com/oauth/v2/authorize",
        token_url="https://slack.com/api/oauth.v2.access",  # noqa: S106
        default_scopes=frozenset({"channels:read", "search:read"}),
    ),
    "github": OAuthProviderConfig(
        provider_id="github",
        authorize_url="https://github.com/login/oauth/authorize",
        token_url="https://github.com/login/oauth/access_token",  # noqa: S106
        default_scopes=frozenset({"repo", "read:user"}),
    ),
    "notion": OAuthProviderConfig(
        provider_id="notion",
        authorize_url="https://api.notion.com/v1/oauth/authorize",
        token_url="https://api.notion.com/v1/oauth/token",  # noqa: S106
        default_scopes=frozenset({"read_content"}),
        supports_pkce=False,
    ),
    "line": OAuthProviderConfig(
        provider_id="line",
        authorize_url="https://access.line.me/oauth2/v2.1/authorize",
        token_url="https://api.line.me/oauth2/v2.1/token",  # noqa: S106
        default_scopes=frozenset({"profile"}),
    ),
    "google_docs": OAuthProviderConfig(
        provider_id="google_docs",
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        token_url="https://oauth2.googleapis.com/token",  # noqa: S106
        default_scopes=frozenset(
            {"https://www.googleapis.com/auth/documents.readonly"}
        ),
    ),
    "google_sheets": OAuthProviderConfig(
        provider_id="google_sheets",
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        token_url="https://oauth2.googleapis.com/token",  # noqa: S106
        default_scopes=frozenset(
            {"https://www.googleapis.com/auth/spreadsheets.readonly"}
        ),
    ),
    "discord": OAuthProviderConfig(
        provider_id="discord",
        authorize_url="https://discord.com/oauth2/authorize",
        token_url="https://discord.com/api/oauth2/token",  # noqa: S106
        default_scopes=frozenset({"guilds", "messages.read"}),
    ),
    "linear": OAuthProviderConfig(
        provider_id="linear",
        authorize_url="https://linear.app/oauth/authorize",
        token_url="https://api.linear.app/oauth/token",  # noqa: S106
        default_scopes=frozenset({"read"}),
    ),
    "jira": OAuthProviderConfig(
        provider_id="jira",
        authorize_url="https://auth.atlassian.com/authorize",
        token_url="https://auth.atlassian.com/oauth/token",  # noqa: S106
        default_scopes=frozenset({"read:jira-work"}),
    ),
    "outlook": OAuthProviderConfig(
        provider_id="outlook",
        authorize_url="https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
        token_url="https://login.microsoftonline.com/common/oauth2/v2.0/token",  # noqa: S106
        default_scopes=frozenset({"Mail.Read", "Calendars.Read"}),
    ),
    "onedrive": OAuthProviderConfig(
        provider_id="onedrive",
        authorize_url="https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
        token_url="https://login.microsoftonline.com/common/oauth2/v2.0/token",  # noqa: S106
        default_scopes=frozenset({"Files.Read"}),
    ),
    "dropbox": OAuthProviderConfig(
        provider_id="dropbox",
        authorize_url="https://www.dropbox.com/oauth2/authorize",
        token_url="https://api.dropboxapi.com/oauth2/token",  # noqa: S106
        default_scopes=frozenset({"files.metadata.read", "files.content.read"}),
    ),
    "airtable": OAuthProviderConfig(
        provider_id="airtable",
        authorize_url="https://airtable.com/oauth2/v1/authorize",
        token_url="https://airtable.com/oauth2/v1/token",  # noqa: S106
        default_scopes=frozenset({"data.records:read", "schema.bases:read"}),
    ),
}


def get_oauth_provider(provider_id: str) -> OAuthProviderConfig:
    """Return OAuthProviderConfig for provider_id or raise ValueError."""
    cfg = _PROVIDERS.get(provider_id)
    if cfg is None:
        raise ValueError(f"Unknown OAuth provider: {provider_id!r}")
    return cfg


__all__ = ["OAuthProviderConfig", "get_oauth_provider"]
