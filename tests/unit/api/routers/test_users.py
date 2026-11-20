"""Unit tests for users router (`GET/PATCH /v1/me` and `/v1/users/me`)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from apps.api.deps import get_app_settings, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.users import router as users_router
from packages.config.settings import Settings
from packages.contracts.common import utc_now
from packages.security.audit import InMemoryAuditSink
from packages.security.jwt_tokens import JwtTokenManager

SECRET = "unit-test-jwt-secret-key-at-least-32-bytes"


@dataclass
class StubUser:
    id: str
    email: str
    name: str
    locale: str = "th"
    plan_id: str = "free"
    role: str = "member"
    is_active: bool = True
    created_at: datetime = field(default_factory=utc_now)


class StubUserRepo:
    def __init__(self, users: list[StubUser]) -> None:
        self.rows = {u.id: u for u in users}

    async def get(self, user_id: str) -> StubUser | None:
        return self.rows.get(user_id)

    async def update_locale(self, user_id: str, locale: str) -> StubUser | None:
        if user := self.rows.get(user_id):
            user.locale = locale
            return user
        return None


class StubUoW:
    def __init__(self, users: list[StubUser]) -> None:
        self.users = StubUserRepo(users)
        self.audit = InMemoryAuditSink()
        self.session = None


def _build_app(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch, uow: StubUoW
) -> FastAPI:
    _ = deterministic_env
    monkeypatch.setenv("JWT_SECRET", SECRET)
    monkeypatch.setenv("DEV_SINGLE_USER_BYPASS", "false")
    cfg = Settings()
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(users_router)
    app.dependency_overrides[get_app_settings] = lambda: cfg

    async def _uow() -> AsyncIterator[Any]:
        yield uow

    app.dependency_overrides[get_uow] = _uow
    return app


def _token_for(user: StubUser) -> str:
    mgr = JwtTokenManager(secret=SECRET)
    return mgr.create_access_token(
        user.id, extra_claims={"email": user.email, "role": user.role}
    )


@pytest.mark.asyncio
async def test_users_me_sees_and_updates_only_self(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    alice = StubUser(
        id="usr_alice", email="alice@example.com", name="Alice", locale="th"
    )
    bob = StubUser(id="usr_bob", email="bob@example.com", name="Bob", locale="en")
    uow = StubUoW([alice, bob])
    app = _build_app(deterministic_env, monkeypatch, uow)
    hdrs = {"Authorization": f"Bearer {_token_for(alice)}"}

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        unauth = await client.get("/v1/me")
        assert unauth.status_code == 401

        r1 = await client.get("/v1/me", headers=hdrs)
        r2 = await client.get("/v1/users/me", headers=hdrs)
        assert r1.status_code == 200 and r2.status_code == 200
        assert r1.json()["id"] == "usr_alice"
        assert r1.json()["email"] == "alice@example.com"
        assert r1.json()["locale"] == "th"

        patch_res = await client.patch(
            "/v1/me",
            headers=hdrs,
            json={"name": "  Alice Updated  ", "locale": "en"},
        )
        assert patch_res.status_code == 200
        body = patch_res.json()
        assert body["id"] == "usr_alice"
        assert body["name"] == "Alice Updated"
        assert body["locale"] == "en"
        assert bob.name == "Bob" and bob.locale == "en"
        assert alice.name == "Alice Updated" and alice.locale == "en"


@pytest.mark.asyncio
async def test_users_me_validation_errors(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    alice = StubUser(id="usr_alice", email="alice@example.com", name="Alice")
    app = _build_app(deterministic_env, monkeypatch, StubUoW([alice]))
    hdrs = {"Authorization": f"Bearer {_token_for(alice)}"}

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        blank_name = await client.patch("/v1/me", headers=hdrs, json={"name": "   "})
        assert blank_name.status_code == 422
        bad_locale = await client.patch("/v1/me", headers=hdrs, json={"locale": "fr"})
        assert bad_locale.status_code == 422
