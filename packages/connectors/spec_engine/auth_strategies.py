"""Vault-backed authentication strategies for spec-driven connectors.

Callers: SpecConnector, OAuth flows, healthcheck.
Constraints: Supports oauth2 (code+PKCE), api_key (header/query/basic), bot_token,
none. All credentials stored encrypted via EnvelopeVault and never logged.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
import urllib.parse
from dataclasses import dataclass
from typing import Any

from packages.connectors.errors import AuthRequiredError
from packages.connectors.spec_engine.schema import SpecAuthConfig
from packages.connectors.vault import EncryptedEnvelope, EnvelopeVault


@dataclass(frozen=True, slots=True)
class PkcePair:
    """OAuth2 PKCE code_verifier and S256 code_challenge."""

    code_verifier: str
    code_challenge: str
    method: str = "S256"

    def __repr__(self) -> str:
        return "PkcePair(method='S256', code_verifier='[REDACTED]')"


def generate_pkce_pair() -> PkcePair:
    """Generate a cryptographically random PKCE verifier and S256 challenge."""
    verifier = (
        base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii").rstrip("=")
    )
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return PkcePair(code_verifier=verifier, code_challenge=challenge)


def build_oauth_authorize_url(
    auth: SpecAuthConfig,
    *,
    client_id: str,
    redirect_uri: str,
    state: str,
    pkce: PkcePair | None = None,
) -> str:
    """Build an OAuth2 authorization URL with optional PKCE challenge."""
    if not auth.authorize_url:
        raise ValueError("authorize_url is required for oauth2 auth")
    query: dict[str, str] = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "state": state,
    }
    if auth.scopes:
        query["scope"] = " ".join(auth.scopes)
    if auth.pkce and pkce is not None:
        query["code_challenge"] = pkce.code_challenge
        query["code_challenge_method"] = pkce.method
    sep = "&" if "?" in auth.authorize_url else "?"
    return f"{auth.authorize_url}{sep}{urllib.parse.urlencode(query)}"


class VaultAuthStore:
    """In-memory or persistent vault-backed credential store keyed by account_id."""

    def __init__(self, vault: EnvelopeVault) -> None:
        self._vault = vault
        self._envelopes: dict[str, EncryptedEnvelope] = {}

    def store_secret(
        self, account_id: str, payload: dict[str, Any]
    ) -> EncryptedEnvelope:
        """Encrypt and store credential payload for an account."""
        envelope = self._vault.encrypt(payload)
        self._envelopes[account_id] = envelope
        return envelope

    def has_secret(self, account_id: str) -> bool:
        """Return True if an encrypted credential exists for account_id."""
        return account_id in self._envelopes

    def apply_auth(
        self,
        *,
        connector_id: str,
        account_id: str,
        auth: SpecAuthConfig,
        headers: dict[str, str],
        params: dict[str, Any],
    ) -> tuple[dict[str, str], dict[str, Any]]:
        """Decrypt account credentials from vault and apply to headers/params."""
        out_headers = dict(headers)
        out_params = dict(params)
        if auth.type == "none":
            return out_headers, out_params

        envelope = self._envelopes.get(account_id)
        if envelope is None:
            raise AuthRequiredError(connector_id)

        secret_data = self._vault.decrypt(envelope)
        if auth.type in {"oauth2", "bot_token"}:
            token = str(
                secret_data.get("access_token") or secret_data.get("token") or ""
            )
            if not token:
                raise AuthRequiredError(connector_id)
            prefix = f"{auth.prefix} " if auth.prefix else ""
            out_headers[auth.header_name] = f"{prefix}{token}"
            return out_headers, out_params

        if auth.type == "api_key":
            api_key = str(secret_data.get("api_key") or secret_data.get("token") or "")
            if not api_key:
                raise AuthRequiredError(connector_id)
            if auth.placement == "query":
                out_params[auth.query_param] = api_key
            elif auth.placement == "basic":
                username = str(secret_data.get("username") or api_key)
                password = str(secret_data.get("password") or "")
                raw = f"{username}:{password}".encode()
                encoded = base64.b64encode(raw).decode("ascii")
                out_headers[auth.header_name] = f"Basic {encoded}"
            else:
                prefix = f"{auth.prefix} " if auth.prefix else ""
                out_headers[auth.header_name] = f"{prefix}{api_key}"
            return out_headers, out_params

        raise AuthRequiredError(connector_id)

    def __repr__(self) -> str:
        return f"VaultAuthStore(accounts={len(self._envelopes)})"


__all__ = [
    "PkcePair",
    "VaultAuthStore",
    "build_oauth_authorize_url",
    "generate_pkce_pair",
]
