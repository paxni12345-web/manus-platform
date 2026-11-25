"""Unit tests for packages/orgs/sso/oidc.py."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
import respx

from packages.contracts.errors import AppError, ErrorCode
from packages.orgs.sso.oidc import (
    OidcConfig,
    build_authorization_url,
    fetch_discovery,
    generate_pkce_pair,
    verify_id_token,
)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _sign_hs256_jwt(payload: dict[str, Any], secret: str, alg: str = "HS256") -> str:
    header = _b64url(
        json.dumps({"alg": alg, "typ": "JWT"}, separators=(",", ":")).encode("utf-8")
    )
    body = _b64url(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header}.{body}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{body}.{_b64url(sig)}"


def _config() -> OidcConfig:
    return OidcConfig(
        issuer="https://idp.example.com",
        client_id="manus-client",
        hs256_secret="super-secret-oidc-key-12345",
        redirect_uri="https://app.manus.local/v1/sso/acme/callback",
    )


@pytest.mark.asyncio
async def test_oidc_discovery_and_pkce_url() -> None:
    cfg = _config()
    with respx.mock(assert_all_called=True) as mock:
        mock.get("https://idp.example.com/.well-known/openid-configuration").respond(
            200,
            json={
                "issuer": "https://idp.example.com",
                "authorization_endpoint": "https://idp.example.com/authorize",
                "token_endpoint": "https://idp.example.com/token",
                "jwks_uri": "https://idp.example.com/jwks.json",
            },
        )
        async with httpx.AsyncClient() as client:
            doc = await fetch_discovery(cfg.issuer, client=client)
    pkce = generate_pkce_pair()
    url = build_authorization_url(doc, cfg, state="st-1", nonce="nonce-1", pkce=pkce)
    assert "code_challenge_method=S256" in url
    assert "nonce=nonce-1" in url


def test_verify_id_token_accepts_valid_and_rejects_forged_aud_nonce_exp() -> None:
    cfg = _config()
    now = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)
    valid_payload = {
        "sub": "idp-user-1",
        "email": "alice@acme.com",
        "iss": cfg.issuer,
        "aud": cfg.client_id,
        "nonce": "nonce-abc",
        "exp": int((now + timedelta(minutes=10)).timestamp()),
    }
    token = _sign_hs256_jwt(valid_payload, cfg.hs256_secret or "")
    claims = verify_id_token(token, config=cfg, expected_nonce="nonce-abc", now=now)
    assert claims.sub == "idp-user-1"
    assert claims.email == "alice@acme.com"

    # Forged signature
    forged = _sign_hs256_jwt(valid_payload, "wrong-secret")
    with pytest.raises(AppError) as exc_sig:
        verify_id_token(forged, config=cfg, expected_nonce="nonce-abc", now=now)
    assert exc_sig.value.code == ErrorCode.AUTH_UNAUTHORIZED

    # Wrong audience
    bad_aud = _sign_hs256_jwt(
        {**valid_payload, "aud": "other-client"}, cfg.hs256_secret or ""
    )
    with pytest.raises(AppError) as exc_aud:
        verify_id_token(bad_aud, config=cfg, expected_nonce="nonce-abc", now=now)
    assert exc_aud.value.code == ErrorCode.AUTH_UNAUTHORIZED

    # Wrong nonce
    with pytest.raises(AppError) as exc_nonce:
        verify_id_token(token, config=cfg, expected_nonce="different-nonce", now=now)
    assert exc_nonce.value.code == ErrorCode.AUTH_UNAUTHORIZED

    # Expired token
    expired = _sign_hs256_jwt(
        {**valid_payload, "exp": int((now - timedelta(minutes=5)).timestamp())},
        cfg.hs256_secret or "",
    )
    with pytest.raises(AppError) as exc_exp:
        verify_id_token(expired, config=cfg, expected_nonce="nonce-abc", now=now)
    assert exc_exp.value.code == ErrorCode.AUTH_TOKEN_EXPIRED
