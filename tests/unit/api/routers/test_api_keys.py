"""Unit tests for API keys router (`GET/POST/DELETE /v1/api-keys`)."""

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
from apps.api.routers.api_keys import router as api_keys_router
from packages.config.settings import Settings
from packages.contracts.common import utc_now
from packages.security.audit import InMemoryAuditSink
from packages.security.jwt_tokens import JwtTokenManager

SECRET = "unit-test-jwt-secret-key-at-least-32-bytes"


@dataclass
class StubUser:
    id: str
    email: str
    name: str = "User"
    role: str = "member"
    is_active: bool = True
    plan_id: str = "free"
    locale: str = "th"
    created_at: datetime = field(default_factory=utc_now)


@dataclass
class StubApiKey:
    id: str
    user_id: str
    name: str
    prefix: str
    key_hash: str
    scopes: list[str]
    created_at: datetime = field(default_factory=utc_now)
    last_used_at: datetime | None = None
    revoked_at: datetime | None = None


class StubUserRepo:
    def __init__(self, users: list[StubUser]) -> None:
        self.rows = {u.id: u for u in users}

    async def get(self, user_id: str) -> StubUser | None:
        return self.rows.get(user_id)


class StubApiKeyRepo:
    def __init__(self) -> None:
        self.rows: dict[str, StubApiKey] = {}
        self._seq = 0

    async def get(self, key_id: str) -> StubApiKey | None:
        return self.rows.get(key_id)

    async def create(
        self,
        *,
        user_id: str,
        prefix: str,
        key_hash: str,
        name: str = "default",
        scopes: tuple[str, ...] | list[str] = (),
    ) -> StubApiKey:
        self._seq += 1
        rec = StubApiKey(
            id=f"key_{self._seq:022d}",
            user_id=user_id,
            name=name,
            prefix=prefix,
            key_hash=key_hash,
            scopes=list(scopes),
        )
        self.rows[rec.id] = rec
        return rec

    async def find_by_prefix(
        self, prefix: str, include_revoked: bool = False
    ) -> StubApiKey | None:
        for r in self.rows.values():
            if r.prefix == prefix and (include_revoked or r.revoked_at is None):
                return r
        return None

    async def list_by_user(
        self, user_id: str, include_revoked: bool = False
    ) -> list[StubApiKey]:
        return [
            r
            for r in self.rows.values()
            if r.user_id == user_id and (include_revoked or r.revoked_at is None)
        ]

    async def revoke(self, key_id: str, user_id: str | None = None) -> bool:
        rec = self.rows.get(key_id)
        if rec is None or (user_id is not None and rec.user_id != user_id):
            return False
        rec.revoked_at = utc_now()
        return True

    async def touch(self, key_id: str) -> bool:
        return key_id in self.rows


class StubUoW:
    def __init__(self, users: list[StubUser]) -> None:
        self.users = StubUserRepo(users)
        self.api_keys = StubApiKeyRepo()
        self.audit = InMemoryAuditSink()


def _build_app(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch, uow: StubUoW
) -> FastAPI:
    _ = deterministic_env
    monkeypatch.setenv("JWT_SECRET", SECRET)
    monkeypatch.setenv("DEV_SINGLE_USER_BYPASS", "false")
    cfg = Settings()
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(api_keys_router)
    app.dependency_overrides[get_app_settings] = lambda: cfg

    async def _uow() -> AsyncIterator[Any]:
        yield uow

    app.dependency_overrides[get_uow] = _uow
    return app


def _jwt(user_id: str, email: str) -> str:
    return JwtTokenManager(secret=SECRET).create_access_token(
        user_id, extra_claims={"email": email, "role": "member"}
    )


@pytest.mark.asyncio
async def test_api_key_secret_returned_once_and_idor_blocked(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    uow = StubUoW(
        [
            StubUser(id="usr_alice", email="alice@example.com"),
            StubUser(id="usr_bob", email="bob@example.com"),
        ]
    )
    app = _build_app(deterministic_env, monkeypatch, uow)
    alice_hdr = {"Authorization": f"Bearer {_jwt('usr_alice', 'alice@example.com')}"}
    bob_hdr = {"Authorization": f"Bearer {_jwt('usr_bob', 'bob@example.com')}"}

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        assert (await client.get("/v1/api-keys")).status_code == 401

        create = await client.post(
            "/v1/api-keys",
            headers=alice_hdr,
            json={"name": "Deploy", "scopes": ["tasks:read"]},
        )
        assert create.status_code == 201
        payload = create.json()
        raw_secret = payload["secret"]
        key_id = payload["api_key"]["id"]
        assert raw_secret.startswith(payload["api_key"]["prefix"] + ".")

        listing = await client.get("/v1/api-keys", headers=alice_hdr)
        assert listing.status_code == 200
        rows = listing.json()
        assert len(rows) == 1
        assert "secret" not in rows[0] and "key_hash" not in rows[0]
        assert raw_secret not in listing.text

        idor_del = await client.delete(f"/v1/api-keys/{key_id}", headers=bob_hdr)
        assert idor_del.status_code == 404

        use_ok = await client.get("/v1/api-keys", headers={"X-API-Key": raw_secret})
        assert use_ok.status_code == 200

        del_ok = await client.delete(f"/v1/api-keys/{key_id}", headers=alice_hdr)
        assert del_ok.status_code == 200 and del_ok.json() == {"ok": True}

        after_rev = await client.get("/v1/api-keys", headers={"X-API-Key": raw_secret})
        assert after_rev.status_code == 401
