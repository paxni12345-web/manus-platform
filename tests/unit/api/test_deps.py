"""Unit tests for apps.api.deps DI providers, auth resolution, and dev-bypass guards.

Covers unauthenticated 401 rejection, JWT/API-key resolution, pagination validation,
and strict rejection of DEV_SINGLE_USER_BYPASS in staging and production.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, cast

import pytest

from apps.api.deps import (
    DEV_USER_ID,
    AuthenticatedUser,
    S3ClientHandle,
    extract_bearer_token,
    get_app_settings,
    get_current_user,
    get_pagination,
    get_redis,
    get_s3_client,
    is_dev_bypass_allowed,
    require_admin,
)
from packages.config.settings import AuthSettings, Settings
from packages.contracts.errors import AppError, ErrorCode
from packages.security.api_key_hashing import generate_api_key, hash_api_key
from packages.security.jwt_tokens import JwtTokenManager


@dataclass
class _StubUser:
    id: str
    email: str
    name: str = "Alice"
    plan_id: str = "pro"
    locale: str = "en"
    role: str = "user"
    is_active: bool = True


@dataclass
class _StubKeyRec:
    id: str
    user_id: str
    prefix: str
    key_hash: str
    revoked_at: Any = None


class _StubUow:
    def __init__(
        self, user: _StubUser | None, key_rec: _StubKeyRec | None = None
    ) -> None:
        self._user = user
        self._key_rec = key_rec
        self.touched: list[str] = []
        self.users = self
        self.api_keys = self

    async def get(self, user_id: str) -> _StubUser | None:
        return self._user if self._user and self._user.id == user_id else None

    async def find_by_prefix(self, prefix: str) -> list[_StubKeyRec]:
        if self._key_rec and self._key_rec.prefix == prefix:
            return [self._key_rec]
        return []

    async def touch(self, key_id: str) -> None:
        self.touched.append(key_id)


def _make_settings(
    deterministic_env: Any,
    *,
    app_env: str = "development",
    bypass: bool = False,
) -> Settings:
    _ = deterministic_env
    base = Settings()
    auth = AuthSettings.model_construct(
        jwt_secret=base.auth.jwt_secret,
        dev_single_user_bypass=bypass,
    )
    return base.model_copy(update={"app_env": app_env, "auth": auth})


@pytest.mark.asyncio
async def test_unauthenticated_user_rejected_with_401_and_dev_bypass_guarded(
    deterministic_env: Any,
) -> None:
    cfg_no_bypass = _make_settings(
        deterministic_env, app_env="development", bypass=False
    )
    with pytest.raises(AppError) as exc_info:
        await get_current_user(
            authorization=None, access_token=None, uow=None, settings=cfg_no_bypass
        )
    assert exc_info.value.code == ErrorCode.AUTH_UNAUTHORIZED
    assert exc_info.value.http_status == 401

    # Dev bypass allowed in development when explicitly enabled.
    cfg_dev_bypass = _make_settings(
        deterministic_env, app_env="development", bypass=True
    )
    assert is_dev_bypass_allowed(cfg_dev_bypass) is True
    dev_user = await get_current_user(
        authorization=None, access_token=None, uow=None, settings=cfg_dev_bypass
    )
    assert dev_user.id == DEV_USER_ID
    assert dev_user.auth_method == "dev_bypass"

    # Dev bypass strictly forbidden in staging and production even if flag is True.
    for prod_env in ("staging", "production"):
        cfg_prod = _make_settings(deterministic_env, app_env=prod_env, bypass=True)
        assert is_dev_bypass_allowed(cfg_prod) is False
        with pytest.raises(AppError) as prod_exc:
            await get_current_user(
                authorization=None, access_token=None, uow=None, settings=cfg_prod
            )
        assert prod_exc.value.code == ErrorCode.AUTH_UNAUTHORIZED


@pytest.mark.asyncio
async def test_jwt_api_key_admin_and_resource_dependencies(
    deterministic_env: Any,
) -> None:
    cfg = _make_settings(deterministic_env, app_env="test", bypass=False)
    assert get_app_settings().app_env == "test"

    # Bearer token extraction & validation.
    assert extract_bearer_token("Bearer tok-123") == "tok-123"
    assert extract_bearer_token(None, "cookie-tok") == "cookie-tok"
    with pytest.raises(AppError) as scheme_exc:
        extract_bearer_token("Basic dXNlcjpwYXNz")
    assert scheme_exc.value.code == ErrorCode.AUTH_UNAUTHORIZED

    # JWT authentication with UoW user lookup.
    assert cfg.auth.jwt_secret is not None
    jwt_mgr = JwtTokenManager(secret=cfg.auth.jwt_secret)
    alice = _StubUser(id="01ARZ3NDEKTSV4RRFFQ69G5FAA", email="alice@example.com")
    uow = _StubUow(alice)
    access_jwt = jwt_mgr.create_access_token(subject=alice.id)
    resolved_jwt = await get_current_user(
        authorization=f"Bearer {access_jwt}",
        access_token=None,
        uow=cast(Any, uow),
        settings=cfg,
    )
    assert resolved_jwt.id == alice.id
    assert resolved_jwt.auth_method == "jwt"

    resolved_cookie_jwt = await get_current_user(
        authorization=None,
        access_token=None,
        manus_access_token=access_jwt,
        uow=cast(Any, uow),
        settings=cfg,
    )
    assert resolved_cookie_jwt.id == alice.id

    # API key authentication with prefix lookup, hash verification, and touch().
    generated = generate_api_key(pepper=cfg.auth.jwt_secret)
    raw_api_key = generated.raw_key.get_secret_value()
    key_rec = _StubKeyRec(
        id="key-1",
        user_id=alice.id,
        prefix=generated.prefix,
        key_hash=hash_api_key(raw_api_key, pepper=cfg.auth.jwt_secret),
    )
    uow_key = _StubUow(alice, key_rec=key_rec)
    resolved_key = await get_current_user(
        authorization=f"Bearer {raw_api_key}",
        access_token=None,
        uow=cast(Any, uow_key),
        settings=cfg,
    )
    assert resolved_key.id == alice.id
    assert resolved_key.auth_method == "api_key"
    assert uow_key.touched == ["key-1"]

    # Inactive user rejected with 401.
    with pytest.raises(AppError) as inactive_exc:
        AuthenticatedUser.from_model(
            _StubUser(id="u2", email="x@example.com", is_active=False),
            auth_method="jwt",
        )
    assert inactive_exc.value.code == ErrorCode.AUTH_UNAUTHORIZED

    # require_admin enforces role == "admin".
    with pytest.raises(AppError) as admin_exc:
        require_admin(resolved_jwt)
    assert admin_exc.value.code == ErrorCode.AUTH_FORBIDDEN
    admin_principal = AuthenticatedUser(
        id="adm", email="adm@example.com", name="Admin", role="admin"
    )
    assert require_admin(admin_principal) == admin_principal

    # Pagination & state-backed Redis/S3 dependencies.
    page = get_pagination(cursor="cur-1", limit=25)
    assert page.cursor == "cur-1" and page.limit == 25
    with pytest.raises(AppError) as page_exc:
        get_pagination(cursor=None, limit=0)
    assert page_exc.value.code == ErrorCode.VALIDATION_ERROR

    fake_redis = object()
    fake_s3 = S3ClientHandle(bucket="b", region="us-east-1", endpoint_url=None)
    req = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(redis=fake_redis, s3_client=fake_s3))
    )
    assert [r async for r in get_redis(cast(Any, req))] == [fake_redis]
    assert [s async for s in get_s3_client(cast(Any, req))] == [fake_s3]
