"""Unit tests for Google/GitHub OAuth2 PKCE client and CSRF state guards."""

from __future__ import annotations

from typing import Any

import pytest
import respx

from apps.api.services.oauth_providers import (
    OAuthProviderClient,
    compute_s256_challenge,
    create_pkce_pair,
    sign_oauth_state,
    verify_oauth_state,
)
from packages.config.settings import Settings
from packages.contracts.api import OAuthProvider
from packages.contracts.errors import AppError, ErrorCode

SECRET = "unit-test-oauth-state-secret-key-32b"


def _settings(deterministic_env: Any, monkeypatch: pytest.MonkeyPatch) -> Settings:
    _ = deterministic_env
    monkeypatch.setenv("JWT_SECRET", SECRET)
    monkeypatch.setenv("WEB_BASE_URL", "http://localhost:3000")
    monkeypatch.setenv("OAUTH_GOOGLE_CLIENT_ID", "google-cid")
    monkeypatch.setenv("OAUTH_GOOGLE_CLIENT_SECRET", "google-csec")
    monkeypatch.setenv("OAUTH_GITHUB_CLIENT_ID", "github-cid")
    monkeypatch.setenv("OAUTH_GITHUB_CLIENT_SECRET", "github-csec")
    return Settings()


def test_pkce_s256_and_state_rejection_cases() -> None:
    pair = create_pkce_pair()
    assert len(pair.code_verifier) >= 43
    assert compute_s256_challenge(pair.code_verifier) == pair.code_challenge

    with pytest.raises(AppError) as bad_ver:
        compute_s256_challenge("too-short")
    assert bad_ver.value.code == ErrorCode.VALIDATION_ERROR

    state = sign_oauth_state(
        provider="google", secret=SECRET, ttl_seconds=120, now=1_000
    )
    parsed = verify_oauth_state(
        state,
        expected_provider="google",
        secret=SECRET,
        expected_state=state,
        now=1_050,
    )
    assert parsed["p"] == "google"

    bad_cases: tuple[tuple[str, OAuthProvider, str | None, int], ...] = (
        ("", "google", None, 1_050),
        (state, "google", "wrong-cookie-state", 1_050),
        (state[:-3] + "xyz", "google", None, 1_050),
        (state, "github", None, 1_050),
        (state, "google", None, 2_000),
    )
    for bad_state, provider, exp_state, now in bad_cases:
        with pytest.raises(AppError) as err:
            verify_oauth_state(
                bad_state,
                expected_provider=provider,
                secret=SECRET,
                expected_state=exp_state,
                now=now,
            )
        assert err.value.code == ErrorCode.AUTH_UNAUTHORIZED


def test_authorization_url_contains_pkce_and_state(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = OAuthProviderClient(_settings(deterministic_env, monkeypatch))
    pair = create_pkce_pair()
    g_url = client.build_authorization_url(
        "google", state="st1", code_challenge=pair.code_challenge
    )
    assert "accounts.google.com/o/oauth2/v2/auth" in g_url
    assert f"code_challenge={pair.code_challenge}" in g_url
    assert "code_challenge_method=S256" in g_url and "state=st1" in g_url

    gh_url = client.build_authorization_url(
        "github", state="st2", code_challenge=pair.code_challenge
    )
    assert "github.com/login/oauth/authorize" in gh_url
    assert "state=st2" in gh_url


@pytest.mark.asyncio
async def test_google_exchange_success_and_unverified_rejected(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = OAuthProviderClient(_settings(deterministic_env, monkeypatch))
    pair = create_pkce_pair()

    with respx.mock(assert_all_called=True) as mock:
        mock.post("https://oauth2.googleapis.com/token").respond(
            200, json={"access_token": "g-tok"}
        )
        mock.get("https://openidconnect.googleapis.com/v1/userinfo").respond(
            200,
            json={
                "sub": "g-123",
                "email": "alice@example.com",
                "email_verified": True,
                "name": "Alice",
            },
        )
        info = await client.exchange_code(
            provider="google", code="auth-code", code_verifier=pair.code_verifier
        )
    assert info.provider == "google" and info.subject == "g-123"
    assert str(info.email) == "alice@example.com"

    with respx.mock(assert_all_called=True) as mock:
        mock.post("https://oauth2.googleapis.com/token").respond(
            200, json={"access_token": "g-tok"}
        )
        mock.get("https://openidconnect.googleapis.com/v1/userinfo").respond(
            200,
            json={
                "sub": "g-123",
                "email": "alice@example.com",
                "email_verified": False,
            },
        )
        with pytest.raises(AppError) as err:
            await client.exchange_code(
                provider="google", code="auth-code", code_verifier=pair.code_verifier
            )
    assert err.value.code == ErrorCode.AUTH_UNAUTHORIZED


@pytest.mark.asyncio
async def test_github_exchange_picks_primary_verified_and_rejects_unverified(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = OAuthProviderClient(_settings(deterministic_env, monkeypatch))
    pair = create_pkce_pair()

    with respx.mock(assert_all_called=True) as mock:
        mock.post("https://github.com/login/oauth/access_token").respond(
            200, json={"access_token": "gh-tok"}
        )
        mock.get("https://api.github.com/user").respond(
            200, json={"id": 42, "login": "octo", "email": None}
        )
        mock.get("https://api.github.com/user/emails").respond(
            200,
            json=[
                {"email": "sec@example.com", "verified": True, "primary": False},
                {"email": "pri@example.com", "verified": True, "primary": True},
            ],
        )
        info = await client.exchange_code(
            provider="github", code="code-1", code_verifier=pair.code_verifier
        )
    assert info.provider == "github" and info.subject == "42"
    assert str(info.email) == "pri@example.com"

    with respx.mock(assert_all_called=True) as mock:
        mock.post("https://github.com/login/oauth/access_token").respond(
            200, json={"access_token": "gh-tok"}
        )
        mock.get("https://api.github.com/user").respond(
            200, json={"id": 42, "login": "octo", "email": "unverified@example.com"}
        )
        mock.get("https://api.github.com/user/emails").respond(
            200,
            json=[
                {"email": "unverified@example.com", "verified": False, "primary": True}
            ],
        )
        with pytest.raises(AppError) as err:
            await client.exchange_code(
                provider="github", code="code-2", code_verifier=pair.code_verifier
            )
    assert err.value.code == ErrorCode.AUTH_UNAUTHORIZED
