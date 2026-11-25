"""Organization OIDC SSO client (discovery, PKCE, token exchange, ID token checks).

Callers: apps/api/routers/sso.py, tests/unit/orgs/sso/test_oidc.py.
Constraints: <= 300 LOC; validates RS256 (JWKS) and HS256, iss, aud, nonce, and exp.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from pydantic import BaseModel, Field

from packages.contracts.errors import AppError, ErrorCode


class OidcConfig(BaseModel):
    """Per-organization OIDC relying party configuration."""

    issuer: str = Field(min_length=1)
    client_id: str = Field(min_length=1)
    client_secret: str | None = None
    redirect_uri: str = Field(min_length=1)
    scopes: list[str] = Field(default_factory=lambda: ["openid", "email", "profile"])
    jwks: dict[str, Any] | None = None
    hs256_secret: str | None = None


class OidcDiscoveryDoc(BaseModel):
    """Subset of OpenID Connect Discovery 1.0 metadata."""

    issuer: str
    authorization_endpoint: str
    token_endpoint: str
    jwks_uri: str


class PkcePair(BaseModel):
    """PKCE code_verifier and S256 code_challenge pair."""

    code_verifier: str
    code_challenge: str
    code_challenge_method: str = "S256"


class OidcClaims(BaseModel):
    """Verified ID token claims."""

    sub: str
    email: str | None = None
    name: str | None = None
    iss: str
    aud: str | list[str]
    nonce: str | None = None
    exp: int
    groups: list[str] = Field(default_factory=list)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64url_decode(segment: str) -> bytes:
    pad = "=" * (-len(segment) % 4)
    try:
        return base64.urlsafe_b64decode((segment + pad).encode("ascii"))
    except ValueError as exc:
        raise AppError(
            ErrorCode.AUTH_UNAUTHORIZED, "Malformed base64url segment in ID token."
        ) from exc


def generate_pkce_pair() -> PkcePair:
    """Generate a high-entropy PKCE code_verifier and S256 code_challenge."""
    verifier = _b64url_encode(secrets.token_bytes(32))
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return PkcePair(code_verifier=verifier, code_challenge=_b64url_encode(digest))


async def fetch_discovery(
    issuer_url: str,
    *,
    client: httpx.AsyncClient | None = None,
) -> OidcDiscoveryDoc:
    """Fetch OIDC discovery JSON from `{issuer}/.well-known/openid-configuration`."""
    base = issuer_url.rstrip("/")
    url = f"{base}/.well-known/openid-configuration"
    if client is not None:
        resp = await client.get(url, timeout=10.0)
    else:
        async with httpx.AsyncClient(timeout=10.0) as http:
            resp = await http.get(url)
    if resp.status_code != 200:
        raise AppError(
            ErrorCode.CONNECTOR_PROVIDER_DOWN,
            f"OIDC discovery failed with status {resp.status_code}.",
        )
    return OidcDiscoveryDoc.model_validate(resp.json())


def build_authorization_url(
    discovery: OidcDiscoveryDoc,
    config: OidcConfig,
    *,
    state: str,
    nonce: str,
    pkce: PkcePair,
) -> str:
    """Build OIDC authorization redirect URL with PKCE S256 and nonce."""
    params = {
        "response_type": "code",
        "client_id": config.client_id,
        "redirect_uri": config.redirect_uri,
        "scope": " ".join(config.scopes),
        "state": state,
        "nonce": nonce,
        "code_challenge": pkce.code_challenge,
        "code_challenge_method": pkce.code_challenge_method,
    }
    return f"{discovery.authorization_endpoint}?{urlencode(params)}"


async def exchange_code(
    discovery: OidcDiscoveryDoc,
    config: OidcConfig,
    *,
    code: str,
    code_verifier: str,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Exchange an authorization code + PKCE verifier for OIDC tokens."""
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": config.redirect_uri,
        "client_id": config.client_id,
        "code_verifier": code_verifier,
    }
    if config.client_secret:
        data["client_secret"] = config.client_secret
    if client is not None:
        resp = await client.post(discovery.token_endpoint, data=data, timeout=10.0)
    else:
        async with httpx.AsyncClient(timeout=10.0) as http:
            resp = await http.post(discovery.token_endpoint, data=data)
    if resp.status_code != 200:
        raise AppError(
            ErrorCode.AUTH_UNAUTHORIZED,
            f"OIDC token exchange failed with status {resp.status_code}.",
        )
    payload = resp.json()
    if not isinstance(payload, dict):
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid OIDC token response.")
    return payload


def _rsa_public_key_from_jwk(jwk: dict[str, Any]) -> rsa.RSAPublicKey:
    n_bytes = _b64url_decode(str(jwk["n"]))
    e_bytes = _b64url_decode(str(jwk["e"]))
    n_int = int.from_bytes(n_bytes, "big")
    e_int = int.from_bytes(e_bytes, "big")
    return rsa.RSAPublicNumbers(e_int, n_int).public_key()


def _verify_rs256(
    signing_input: bytes,
    signature: bytes,
    kid: str | None,
    jwks: dict[str, Any],
) -> None:
    keys = jwks.get("keys", [])
    if not isinstance(keys, list) or not keys:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "No JWKS keys available.")
    candidates = [
        k for k in keys if isinstance(k, dict) and (kid is None or k.get("kid") == kid)
    ]
    if not candidates:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Matching JWK kid not found.")
    for jwk in candidates:
        if jwk.get("kty") != "RSA":
            continue
        pub = _rsa_public_key_from_jwk(jwk)
        try:
            pub.verify(signature, signing_input, padding.PKCS1v15(), hashes.SHA256())
            return
        except InvalidSignature:
            continue
    raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid ID token RS256 signature.")


def _verify_hs256(signing_input: bytes, signature: bytes, secret: str) -> None:
    expected = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    if not hmac.compare_digest(signature, expected):
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid ID token HS256 signature.")


def verify_id_token(
    id_token: str,
    *,
    config: OidcConfig,
    expected_nonce: str,
    jwks: dict[str, Any] | None = None,
    now: datetime | None = None,
    clock_skew_seconds: int = 60,
) -> OidcClaims:
    """Verify OIDC ID token signature, iss, aud, nonce, and expiration."""
    parts = id_token.split(".")
    if len(parts) != 3:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Malformed OIDC ID token.")
    header_raw, payload_raw, sig_raw = parts
    try:
        header = json.loads(_b64url_decode(header_raw).decode("utf-8"))
        payload = json.loads(_b64url_decode(payload_raw).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid ID token JSON.") from exc
    if not isinstance(header, dict) or not isinstance(payload, dict):
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid ID token structure.")

    alg = str(header.get("alg", ""))
    signing_input = f"{header_raw}.{payload_raw}".encode("ascii")
    signature = _b64url_decode(sig_raw)

    if alg == "RS256":
        key_set = jwks if jwks is not None else config.jwks
        if key_set is None:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "JWKS required for RS256 ID token."
            )
        kid = header.get("kid")
        _verify_rs256(
            signing_input, signature, str(kid) if kid is not None else None, key_set
        )
    elif alg == "HS256":
        secret = config.hs256_secret or config.client_secret
        if not secret:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "Secret required for HS256 ID token."
            )
        _verify_hs256(signing_input, signature, secret)
    else:
        raise AppError(
            ErrorCode.AUTH_UNAUTHORIZED, f"Unsupported ID token algorithm '{alg}'."
        )

    if payload.get("iss") != config.issuer:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "OIDC ID token issuer mismatch.")

    aud = payload.get("aud")
    aud_ok = (isinstance(aud, str) and aud == config.client_id) or (
        isinstance(aud, list) and config.client_id in aud
    )
    if not aud_ok:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "OIDC ID token audience mismatch.")

    if payload.get("nonce") != expected_nonce:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "OIDC ID token nonce mismatch.")

    exp = payload.get("exp")
    if not isinstance(exp, int):
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "OIDC ID token missing exp claim.")
    current_ts = int((now or datetime.now(tz=UTC)).timestamp())
    if current_ts > exp + clock_skew_seconds:
        raise AppError(ErrorCode.AUTH_TOKEN_EXPIRED, "OIDC ID token has expired.")

    nbf = payload.get("nbf")
    if isinstance(nbf, int) and current_ts + clock_skew_seconds < nbf:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "OIDC ID token not yet valid.")

    return OidcClaims.model_validate(payload)


__all__ = [
    "OidcClaims",
    "OidcConfig",
    "OidcDiscoveryDoc",
    "PkcePair",
    "build_authorization_url",
    "exchange_code",
    "fetch_discovery",
    "generate_pkce_pair",
    "verify_id_token",
]
