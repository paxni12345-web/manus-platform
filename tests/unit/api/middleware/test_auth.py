"""Unit tests for JWT/API-key auth middleware, scopes, and dev bypass guards."""

from __future__ import annotations

import json
from collections.abc import Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import pytest
from pydantic import ValidationError

from apps.api.middleware.auth import (
    AuthMiddleware,
    AuthPrincipal,
    authenticate_credentials,
    enforce_scopes,
    is_dev_auth_bypass_allowed,
)
from packages.config.settings import Settings
from packages.contracts.errors import AppError, ErrorCode
from packages.security.api_key_hashing import generate_api_key
from packages.security.jwt_tokens import JwtTokenManager

SECRET = "unit-test-jwt-secret-key-at-least-32-bytes"


@dataclass
class FakeUser:
    id: str
    email: str
    role: str = "member"
    is_active: bool = True


@dataclass
class FakeApiKey:
    id: str
    user_id: str
    prefix: str
    key_hash: str
    scopes: list[str]
    revoked_at: datetime | None = None
    last_used_at: datetime | None = None


class FakeRepoUoW:
    def __init__(self, users: list[FakeUser], keys: list[FakeApiKey]) -> None:
        self._users = {u.id: u for u in users}
        self._keys = keys
        self.touched: list[str] = []
        self.users = self
        self.api_keys = self

    async def get(self, user_id: str) -> FakeUser | None:
        return self._users.get(user_id)

    async def find_by_prefix(
        self, prefix: str, include_revoked: bool = False
    ) -> FakeApiKey | None:
        for k in self._keys:
            if k.prefix == prefix and (include_revoked or k.revoked_at is None):
                return k
        return None

    async def touch(self, key_id: str) -> bool:
        self.touched.append(key_id)
        return True


def _settings(
    deterministic_env: Any,
    monkeypatch: pytest.MonkeyPatch,
    *,
    env: str = "test",
    bypass: bool = False,
) -> Settings:
    _ = deterministic_env
    monkeypatch.setenv("APP_ENV", env)
    monkeypatch.setenv("JWT_SECRET", SECRET)
    monkeypatch.setenv("DEV_SINGLE_USER_BYPASS", "true" if bypass else "false")
    return Settings()


async def _run_asgi(
    mw: AuthMiddleware,
    *,
    path: str = "/v1/tasks",
    headers: Sequence[tuple[bytes, bytes]] = (),
) -> tuple[int, dict[str, Any], AuthPrincipal | None]:
    captured_status = 200
    captured_body = bytearray()
    seen_auth: list[AuthPrincipal | None] = []

    async def inner(scope: dict[str, Any], receive: Any, send: Any) -> None:
        seen_auth.append(scope["state"].get("auth"))
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b'{"ok":true}'})

    async def recv() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(msg: dict[str, Any]) -> None:
        nonlocal captured_status
        if msg["type"] == "http.response.start":
            captured_status = msg["status"]
        elif msg["type"] == "http.response.body":
            captured_body.extend(msg.get("body", b""))

    app_mw = AuthMiddleware(
        inner,
        settings=mw._settings,
        uow_factory=mw._uow_factory,
        required_scopes=mw._scopes,
        public_paths=mw._public,
        optional=mw._opt,
    )
    scope = {"type": "http", "path": path, "headers": list(headers), "state": {}}
    await app_mw(scope, recv, send)
    payload = json.loads(captured_body.decode("utf-8")) if captured_body else {}
    return captured_status, payload, (seen_auth[0] if seen_auth else None)


@pytest.mark.asyncio
async def test_expired_jwt_returns_401_and_cookie_jwt_succeeds(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _settings(deterministic_env, monkeypatch)
    mgr = JwtTokenManager(secret=SECRET, access_ttl_seconds=60)
    expired = mgr.create_access_token("usr_1", now=1_000)

    with pytest.raises(AppError) as err:
        await authenticate_credentials(
            headers={"Authorization": f"Bearer {expired}"},
            cookies={},
            settings=cfg,
            now=2_000,
        )
    assert err.value.code == ErrorCode.AUTH_TOKEN_EXPIRED
    assert err.value.http_status == 401

    mw = AuthMiddleware(lambda *a: None, settings=cfg)  # type: ignore[arg-type]
    status_code, body, principal = await _run_asgi(
        mw, headers=[(b"authorization", f"Bearer {expired}".encode())]
    )
    assert status_code == 401
    assert body["code"] == "AUTH_TOKEN_EXPIRED"
    assert principal is None

    fresh = mgr.create_access_token("usr_1", extra_claims={"email": "u@e.com"})
    ok_status, _, ok_p = await _run_asgi(
        mw, headers=[(b"cookie", f"manus_access_token={fresh}".encode())]
    )
    assert ok_status == 200
    assert ok_p is not None and ok_p.user_id == "usr_1" and ok_p.auth_method == "jwt"


@pytest.mark.asyncio
async def test_api_key_insufficient_scope_returns_403_and_wildcard_passes(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _settings(deterministic_env, monkeypatch)
    gen = generate_api_key(pepper=SECRET)
    user = FakeUser(id="usr_alice", email="a@example.com")
    key = FakeApiKey(
        id="key_1",
        user_id="usr_alice",
        prefix=gen.prefix,
        key_hash=gen.key_hash,
        scopes=["tasks:read"],
    )
    uow = FakeRepoUoW([user], [key])

    @asynccontextmanager
    async def uow_factory() -> Any:
        yield uow

    mw = AuthMiddleware(
        lambda *a: None,  # type: ignore[arg-type]
        settings=cfg,
        uow_factory=uow_factory,
        required_scopes=("tasks:write",),
    )
    status_code, body, _ = await _run_asgi(
        mw, headers=[(b"x-api-key", gen.raw_key.get_secret_value().encode())]
    )
    assert status_code == 403
    assert body["code"] == "AUTH_FORBIDDEN"
    assert "tasks:write" in body["details"]["missing_scopes"]

    wild_principal = AuthPrincipal(
        user_id="usr_alice", email="a@example.com", scopes=("tasks:*",)
    )
    enforce_scopes(wild_principal, ("tasks:read", "tasks:write"))


@pytest.mark.asyncio
async def test_dev_bypass_strictly_blocked_in_staging_and_production(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    base_cfg = _settings(deterministic_env, monkeypatch, env="development", bypass=True)
    for prod_env in ("production", "staging"):
        monkeypatch.setenv("APP_ENV", prod_env)
        monkeypatch.setenv("DEV_SINGLE_USER_BYPASS", "true")
        with pytest.raises(ValidationError, match="DEV_SINGLE_USER_BYPASS"):
            Settings()
        bypass_cfg = base_cfg.model_copy(
            update={
                "app_env": prod_env,
                "auth": base_cfg.auth.model_copy(
                    update={"dev_single_user_bypass": True, "jwt_secret": None}
                ),
            }
        )
        assert is_dev_auth_bypass_allowed(bypass_cfg) is False
        with pytest.raises(AppError) as err:
            await authenticate_credentials(headers={}, cookies={}, settings=bypass_cfg)
        assert err.value.code == ErrorCode.AUTH_UNAUTHORIZED

    assert is_dev_auth_bypass_allowed(base_cfg) is True
    p = await authenticate_credentials(headers={}, cookies={}, settings=base_cfg)
    assert p.auth_method == "dev_bypass"
