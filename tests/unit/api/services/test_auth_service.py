"""Unit tests for AuthService OAuth login, rotation, reuse revocation, logout."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import fakeredis.aioredis
import pytest
import respx

from apps.api.middleware.auth import authenticate_jwt_token
from apps.api.services.auth_service import (
    AuthService,
    InMemoryRefreshTokenStore,
    RedisRefreshTokenStore,
)
from apps.api.services.oauth_providers import create_pkce_pair, sign_oauth_state
from packages.config.settings import Settings
from packages.contracts.api import OAuthCallbackRequest
from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.security.audit import InMemoryAuditSink

SECRET = "unit-test-jwt-secret-key-at-least-32-bytes"


@dataclass
class StubUser:
    id: str
    email: str
    name: str
    role: str = "member"
    locale: str = "th"
    plan_id: str = "free"
    is_active: bool = True
    oauth_provider: str | None = "google"
    oauth_subject: str | None = "sub-1"
    created_at: datetime = field(default_factory=utc_now)


class StubUserRepo:
    def __init__(self) -> None:
        self.rows: dict[str, StubUser] = {}
        self.seq = 0

    async def get(self, user_id: str) -> StubUser | None:
        return self.rows.get(user_id)

    async def upsert_from_oauth(
        self, *, provider: str, subject: str, email: str, name: str, locale: str = "th"
    ) -> StubUser:
        for u in self.rows.values():
            if u.oauth_provider == provider and u.oauth_subject == subject:
                u.email, u.name = email, name
                return u
        self.seq += 1
        uid = f"usr_{self.seq:022d}"
        user = StubUser(
            id=uid,
            email=email,
            name=name,
            locale=locale,
            oauth_provider=provider,
            oauth_subject=subject,
        )
        self.rows[uid] = user
        return user


class StubUoW:
    def __init__(self) -> None:
        self.users = StubUserRepo()
        self.audit = InMemoryAuditSink()


def _cfg(deterministic_env: Any, monkeypatch: pytest.MonkeyPatch) -> Settings:
    _ = deterministic_env
    monkeypatch.setenv("JWT_SECRET", SECRET)
    monkeypatch.setenv("OAUTH_GOOGLE_CLIENT_ID", "g-cid")
    monkeypatch.setenv("OAUTH_GOOGLE_CLIENT_SECRET", "g-sec")
    return Settings()


@pytest.mark.asyncio
async def test_refresh_reuse_detection_revokes_entire_family(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _cfg(deterministic_env, monkeypatch)
    fake_redis = fakeredis.aioredis.FakeRedis()
    store = RedisRefreshTokenStore(fake_redis)
    now_box = [1_700_000_000]
    svc = AuthService(cfg, refresh_store=store, clock=lambda: now_box[0])
    uow: Any = StubUoW()

    pkce = create_pkce_pair()
    state = sign_oauth_state(provider="google", secret=SECRET, now=now_box[0])
    with respx.mock(assert_all_called=True) as mock:
        mock.post("https://oauth2.googleapis.com/token").respond(
            200, json={"access_token": "g-tok"}
        )
        mock.get("https://openidconnect.googleapis.com/v1/userinfo").respond(
            200,
            json={
                "sub": "g-sub-1",
                "email": "alice@example.com",
                "email_verified": True,
                "name": "Alice",
            },
        )
        first = await svc.handle_oauth_callback(
            uow,
            provider="google",
            payload=OAuthCallbackRequest(
                code="code-1", state=state, code_verifier=pkce.code_verifier
            ),
            expected_state=state,
        )

    now_box[0] += 5
    rotated = await svc.refresh_session(
        uow, refresh_token=first.tokens.refresh_token, ip="1.2.3.4"
    )
    assert rotated.tokens.family_id == first.tokens.family_id
    assert rotated.tokens.refresh_token != first.tokens.refresh_token

    # Replaying the already-rotated rt1 must fail and revoke the whole family.
    with pytest.raises(AppError) as reuse_err:
        await svc.refresh_session(
            uow, refresh_token=first.tokens.refresh_token, ip="9.9.9.9"
        )
    assert reuse_err.value.code == ErrorCode.AUTH_UNAUTHORIZED
    assert any(e.action == "auth.refresh_reuse" for e in uow.audit.events)

    # Even the legitimate rt2 from the same family is now rejected.
    with pytest.raises(AppError) as fam_err:
        await svc.refresh_session(uow, refresh_token=rotated.tokens.refresh_token)
    assert fam_err.value.code == ErrorCode.AUTH_UNAUTHORIZED
    await fake_redis.aclose()


@pytest.mark.asyncio
async def test_logout_revokes_access_and_refresh_and_disabled_user_blocked(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _cfg(deterministic_env, monkeypatch)
    store = InMemoryRefreshTokenStore()
    now_box = [1_700_000_000]
    svc = AuthService(cfg, refresh_store=store, clock=lambda: now_box[0])
    uow: Any = StubUoW()
    user = await uow.users.upsert_from_oauth(
        provider="google", subject="sub-9", email="bob@example.com", name="Bob"
    )
    toks = await svc.issue_tokens_for_user(user)

    principal = await authenticate_jwt_token(
        toks.access_token,
        settings=cfg,
        now=now_box[0],
        revocation_check=store.is_access_jti_revoked,
    )
    assert principal.user_id == user.id

    await svc.logout(
        uow, refresh_token=toks.refresh_token, access_token=toks.access_token
    )
    with pytest.raises(AppError):
        await authenticate_jwt_token(
            toks.access_token,
            settings=cfg,
            now=now_box[0],
            revocation_check=store.is_access_jti_revoked,
        )
    with pytest.raises(AppError):
        await svc.refresh_session(uow, refresh_token=toks.refresh_token)

    user.is_active = False
    state = sign_oauth_state(provider="google", secret=SECRET, now=now_box[0])
    pkce = create_pkce_pair()
    with respx.mock(assert_all_called=True) as mock:
        mock.post("https://oauth2.googleapis.com/token").respond(
            200, json={"access_token": "g-tok"}
        )
        mock.get("https://openidconnect.googleapis.com/v1/userinfo").respond(
            200,
            json={
                "sub": "sub-9",
                "email": "bob@example.com",
                "email_verified": True,
                "name": "Bob",
            },
        )
        with pytest.raises(AppError) as dis_err:
            await svc.handle_oauth_callback(
                uow,
                provider="google",
                payload=OAuthCallbackRequest(
                    code="c", state=state, code_verifier=pkce.code_verifier
                ),
            )
    assert dis_err.value.code == ErrorCode.AUTH_FORBIDDEN
