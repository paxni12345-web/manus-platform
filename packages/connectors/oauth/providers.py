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
}


def get_oauth_provider(provider_id: str) -> OAuthProviderConfig:
    """Return OAuthProviderConfig for provider_id or raise ValueError."""
    cfg = _PROVIDERS.get(provider_id)
    if cfg is None:
        raise ValueError(f"Unknown OAuth provider: {provider_id!r}")
    return cfg


__all__ = ["OAuthProviderConfig", "get_oauth_provider"]
