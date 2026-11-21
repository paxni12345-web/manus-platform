"""OAuth2 Authorization Code + PKCE flow manager with single-use state store.

Callers: API connectors router, OAuth callback handler.
Constraints: State bound to user_id with 10-minute TTL; single-use consumption.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import urlencode

from packages.connectors.errors import AuthRequiredError
from packages.connectors.oauth.providers import get_oauth_provider
from packages.contracts.common import utc_now
from packages.contracts.connector import OAuthStartResult


@dataclass(frozen=True, slots=True)
class OAuthStateRecord:
    """Server-side PKCE state bound to the initiating user and connector."""

    state: str
    user_id: str
    connector_id: str
    code_verifier: str
    redirect_uri: str
    scopes: frozenset[str]
    expires_at: datetime


def _pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


class OAuthFlowManager:
    """Manages PKCE state creation and single-use callback verification."""

    def __init__(self, *, ttl_seconds: int = 600) -> None:
        self._ttl_seconds = ttl_seconds
        self._states: dict[str, OAuthStateRecord] = {}

    def start(
        self,
        *,
        user_id: str,
        connector_id: str,
        client_id: str,
        redirect_uri: str,
        scopes: Iterable[str] = (),
        now: datetime | None = None,
    ) -> OAuthStartResult:
        """Create a single-use PKCE state and return the provider authorize URL."""
        provider = get_oauth_provider(connector_id)
        granted_scopes = frozenset(scopes) or provider.default_scopes
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(48)
        current = now or utc_now()
        expires_at = current + timedelta(seconds=self._ttl_seconds)

        self._states[state] = OAuthStateRecord(
            state=state,
            user_id=user_id,
            connector_id=connector_id,
            code_verifier=verifier,
            redirect_uri=redirect_uri,
            scopes=granted_scopes,
            expires_at=expires_at,
        )

        params: dict[str, str] = {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": " ".join(sorted(granted_scopes)),
            "state": state,
        }
        if provider.supports_pkce:
            params["code_challenge"] = _pkce_challenge(verifier)
            params["code_challenge_method"] = "S256"

        authorize_url = f"{provider.authorize_url}?{urlencode(params)}"
        return OAuthStartResult(
            authorize_url=authorize_url, state=state, expires_at=expires_at
        )

    def consume_state(
        self, *, state: str, user_id: str, now: datetime | None = None
    ) -> OAuthStateRecord:
        """Consume and validate a PKCE state; reject invalid, expired, or wrong user."""
        record = self._states.pop(state, None)
        if record is None or record.user_id != user_id:
            raise AuthRequiredError("oauth")
        current = now or utc_now()
        if record.expires_at <= current:
            raise AuthRequiredError(record.connector_id)
        return record


__all__ = ["OAuthFlowManager", "OAuthStateRecord"]
