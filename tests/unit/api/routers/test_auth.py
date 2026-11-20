"""Unit tests for auth HTTP router: OAuth PKCE, cookies, CSRF, refresh reuse."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx
import pytest
import respx
from fastapi import FastAPI

from apps.api.deps import get_app_settings, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.auth import (
    ACCESS_COOKIE_NAME,
    OAUTH_STATE_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    get_refresh_store,
)
from apps.api.routers.auth import (
    router as auth_router,
)
from apps.api.services.auth_service import InMemoryRefreshTokenStore
from apps.api.services.oauth_providers import create_pkce_pair
from packages.config.settings import Settings
from packages.contracts.common import utc_now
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
    oauth_provider: str | None = None
    oauth_subject: str | None = None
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


def _build_app(deterministic_env: Any, monkeypatch: pytest.MonkeyPatch) -> FastAPI:
    _ = deterministic_env
    monkeypatch.setenv("JWT_SECRET", SECRET)
    monkeypatch.setenv("DEV_SINGLE_USER_BYPASS", "false")
    monkeypatch.setenv("WEB_BASE_URL", "http://localhost:3000")
    monkeypatch.setenv("API_BASE_URL", "http://localhost:8000")
    monkeypatch.setenv("OAUTH_GOOGLE_CLIENT_ID", "g-cid")
    monkeypatch.setenv("OAUTH_GOOGLE_CLIENT_SECRET", "g-sec")
    cfg = Settings()
    store = InMemoryRefreshTokenStore()
    uow = StubUoW()

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(auth_router)
    app.dependency_overrides[get_app_settings] = lambda: cfg
    app.dependency_overrides[get_refresh_store] = lambda: store

    async def _uow() -> AsyncIterator[Any]:
        yield uow

    app.dependency_overrides[get_uow] = _uow
    return app


@pytest.mark.asyncio
async def test_oauth_start_authorize_callback_cookies_and_me(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _build_app(deterministic_env, monkeypatch)
    pkce = create_pkce_pair()

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        authz = await client.get(
            f"/v1/auth/oauth/google/authorize?code_challenge={pkce.code_challenge}",
            follow_redirects=False,
        )
        assert authz.status_code == 302
        assert "accounts.google.com" in authz.headers["location"]

        start = await client.get("/v1/auth/oauth/google/start")
        assert start.status_code == 200
        state = start.json()["state"]
        assert OAUTH_STATE_COOKIE_NAME in start.cookies
        set_cookies = " ".join(start.headers.get_list("set-cookie")).lower()
        assert "httponly" in set_cookies and "samesite=lax" in set_cookies

        bad = await client.post(
            "/v1/auth/oauth/google/callback",
            json={
                "code": "c1",
                "state": "tampered",
                "code_verifier": pkce.code_verifier,
            },
        )
        assert bad.status_code == 401

        with respx.mock(assert_all_called=True) as mock:
            mock.post("https://oauth2.googleapis.com/token").respond(
                200, json={"access_token": "g-tok"}
            )
            mock.get("https://openidconnect.googleapis.com/v1/userinfo").respond(
                200,
                json={
                    "sub": "g-1",
                    "email": "alice@example.com",
                    "email_verified": True,
                    "name": "Alice",
                },
            )
            cb = await client.post(
                "/v1/auth/oauth/google/callback",
                json={
                    "code": "ok-code",
                    "state": state,
                    "code_verifier": pkce.code_verifier,
                },
            )
        assert cb.status_code == 200
        assert cb.json()["access_token"]
        assert ACCESS_COOKIE_NAME in client.cookies
        assert REFRESH_COOKIE_NAME in client.cookies
        assert SESSION_COOKIE_NAME in client.cookies

        me = await client.get("/v1/auth/me")
        assert me.status_code == 200 and me.json()["email"] == "alice@example.com"


@pytest.mark.asyncio
async def test_csrf_refresh_reuse_revocation_and_logout(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _build_app(deterministic_env, monkeypatch)
    pkce = create_pkce_pair()

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        st = (await client.get("/v1/auth/oauth/google/start")).json()["state"]
        with respx.mock(assert_all_called=True) as mock:
            mock.post("https://oauth2.googleapis.com/token").respond(
                200, json={"access_token": "g-tok"}
            )
            mock.get("https://openidconnect.googleapis.com/v1/userinfo").respond(
                200,
                json={
                    "sub": "g-2",
                    "email": "bob@example.com",
                    "email_verified": True,
                    "name": "Bob",
                },
            )
            await client.post(
                "/v1/auth/oauth/google/callback",
                json={"code": "c", "state": st, "code_verifier": pkce.code_verifier},
            )

        rt1 = client.cookies[REFRESH_COOKIE_NAME]
        bad_origin = await client.post(
            "/v1/auth/refresh", headers={"Origin": "https://evil.example"}
        )
        assert bad_origin.status_code == 403

        ref1 = await client.post(
            "/v1/auth/refresh", headers={"Origin": "http://localhost:3000"}
        )
        assert ref1.status_code == 200
        rt2 = client.cookies[REFRESH_COOKIE_NAME]
        assert rt2 and rt2 != rt1

        # Replaying rotated rt1 fails 401 and revokes rt2's entire token family.
        client.cookies.delete(REFRESH_COOKIE_NAME)
        reuse = await client.post("/v1/auth/refresh", json={"refresh_token": rt1})
        assert reuse.status_code == 401
        fam_revoked = await client.post("/v1/auth/refresh", json={"refresh_token": rt2})
        assert fam_revoked.status_code == 401

        assert (await client.get("/v1/auth/me")).status_code == 200
        out = await client.post(
            "/v1/auth/logout",
            headers={"Origin": "http://localhost:3000"},
            cookies={"manus_csrf": "tok1", **dict(client.cookies)},
        )
        assert out.status_code == 200 and out.json() == {"ok": True}
        assert not client.cookies.get(REFRESH_COOKIE_NAME)
        assert (await client.get("/v1/auth/me")).status_code == 401
