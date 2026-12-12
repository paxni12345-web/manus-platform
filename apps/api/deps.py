"""FastAPI dependency providers for settings, DB/UoW, Redis, S3, pagination, auth.

Callers: apps.api.routers.*, apps.api.main, API unit tests.
Constraints: DEV_SINGLE_USER_BYPASS is strictly forbidden in staging/production.
"""

from __future__ import annotations

import contextlib
import importlib
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Cookie, Depends, Header, Query, Request
from pydantic import SecretStr, ValidationError

from packages.config.settings import Settings, get_settings
from packages.contracts.api import PageParams
from packages.contracts.errors import AppError, ErrorCode
from packages.security.api_key_hashing import extract_api_key_prefix, verify_api_key
from packages.security.jwt_tokens import JwtTokenManager

DEV_USER_ID = "01ARZ3NDEKTSV4RRFFQ69G5FAV"
DEV_USER_EMAIL = "dev@manus.example"
_FORBIDDEN_BYPASS_ENVS = frozenset({"production", "staging"})
_NO_REQUEST: Any = None


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    """Resolved principal attached to authenticated API requests."""

    id: str
    email: str
    name: str
    plan_id: str = "free"
    locale: str = "th"
    role: str = "user"
    is_active: bool = True
    auth_method: str = "jwt"

    @classmethod
    def from_model(cls, user: Any, *, auth_method: str) -> AuthenticatedUser:
        """Build active principal from an ORM/stub user object."""
        if not getattr(user, "is_active", True):
            raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "User account is inactive.")
        return cls(
            id=str(user.id),
            email=str(user.email),
            name=str(user.name),
            plan_id=str(getattr(user, "plan_id", "free")),
            locale=str(getattr(user, "locale", "th")),
            role=str(getattr(user, "role", "user")),
            auth_method=auth_method,
        )


@dataclass(frozen=True, slots=True)
class S3ClientHandle:
    """Typed S3 configuration/client carrier derived from Settings.s3."""

    bucket: str
    region: str
    endpoint_url: str | None
    client: Any = None


def _state_attr(request: Any, name: str) -> Any:
    return getattr(getattr(getattr(request, "app", None), "state", None), name, None)


def get_app_settings() -> Settings:
    """Provide cached application Settings instance for request handlers."""
    return get_settings()


async def get_uow(request: Request = _NO_REQUEST) -> AsyncIterator[Any]:
    """Yield an async UnitOfWork scoped to the current request lifecycle."""
    uow_cls = importlib.import_module("packages.db.unit_of_work").UnitOfWork
    async with uow_cls(session_factory=_state_attr(request, "session_factory")) as uow:
        yield uow


async def get_optional_uow(request: Request = _NO_REQUEST) -> AsyncIterator[Any | None]:
    """Yield UnitOfWork when a DB session_factory or override exists, else None."""
    import inspect

    app = getattr(request, "app", None)
    overrides = getattr(app, "dependency_overrides", {}) if app is not None else {}
    if get_uow in overrides:
        fn = overrides[get_uow]
        sig = inspect.signature(fn)
        res = fn(request) if sig.parameters else fn()
        if inspect.isawaitable(res):
            res = await res
        if hasattr(res, "__aiter__"):
            async for uow in res:
                yield uow
            return
        yield res
        return
    sf = _state_attr(request, "session_factory")
    if sf is None:
        yield None
        return
    uow_cls = importlib.import_module("packages.db.unit_of_work").UnitOfWork
    async with uow_cls(session_factory=sf) as uow:
        yield uow


async def get_db(request: Request = _NO_REQUEST) -> AsyncIterator[Any]:
    """Yield the underlying SQLAlchemy AsyncSession from UnitOfWork."""
    async for uow in get_uow(request):
        yield uow.session


async def get_redis(request: Request = _NO_REQUEST) -> AsyncIterator[Any]:
    """Provide async Redis client from app state or Settings.redis config."""
    if (shared := _state_attr(request, "redis")) is not None:
        yield shared
        return
    cfg = get_app_settings().redis
    pwd = cfg.password.get_secret_value() if cfg.password else None
    client = importlib.import_module("redis.asyncio").from_url(
        cfg.url, password=pwd, max_connections=cfg.max_connections
    )
    try:
        yield client
    finally:
        fn = getattr(client, "aclose", None) or getattr(client, "close", None)
        if callable(fn):
            await fn()


def _require_jwt_secret(settings: Settings) -> SecretStr:
    if (secret := settings.auth.jwt_secret) is None:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "JWT secret is not configured.")
    return secret


async def get_s3_client(request: Request = _NO_REQUEST) -> AsyncIterator[Any]:
    """Provide S3 client from app state or build an aiobotocore/boto3 client."""
    if (shared := _state_attr(request, "s3_client")) is not None:
        yield shared
        return
    s3 = get_app_settings().s3
    ak = s3.access_key_id.get_secret_value() if s3.access_key_id else ""
    sk = s3.secret_access_key.get_secret_value() if s3.secret_access_key else ""
    conn = {
        "region_name": s3.region,
        "endpoint_url": s3.endpoint_url,
        "aws_access_key_id": ak,
        "aws_secret_access_key": sk,
    }
    try:
        mod = importlib.import_module("aiobotocore.session")
        async with mod.get_session().create_client("s3", **conn) as client:
            yield client
        return
    except ImportError:
        b3: Any = None
        with contextlib.suppress(ImportError):
            b3 = importlib.import_module("boto3").client("s3", **conn)
        yield S3ClientHandle(s3.bucket, s3.region, s3.endpoint_url, client=b3)


def get_pagination(
    cursor: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PageParams:
    """Validate cursor and limit query parameters into PageParams."""
    try:
        return PageParams(cursor=cursor, limit=limit)
    except ValidationError as exc:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Invalid pagination.",
            details={"errors": exc.errors()},
        ) from exc


def extract_bearer_token(
    authorization: str | None, cookie_token: str | None = None
) -> str | None:
    """Extract bearer token from Authorization header or fallback cookie."""
    if isinstance(authorization, str) and authorization.strip():
        scheme, _, creds = authorization.strip().partition(" ")
        if scheme.lower() == "bearer" and creds.strip():
            return creds.strip()
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Authorization must use Bearer.")
    if isinstance(cookie_token, str) and cookie_token.strip():
        return cookie_token.strip()
    return None


def is_dev_bypass_allowed(settings: Settings) -> bool:
    """Return True only when dev_single_user_bypass is enabled in non-prod env."""
    return (
        bool(settings.auth.dev_single_user_bypass)
        and settings.app_env not in _FORBIDDEN_BYPASS_ENVS
    )


async def _authenticate_api_key(
    raw_key: str, *, uow: Any, settings: Settings
) -> AuthenticatedUser:
    pepper = _require_jwt_secret(settings)
    for rec in await uow.api_keys.find_by_prefix(extract_api_key_prefix(raw_key)):
        if getattr(rec, "revoked_at", None) is not None:
            continue
        if verify_api_key(raw_key, rec.key_hash, pepper=pepper):
            if callable(touch := getattr(uow.api_keys, "touch", None)):
                await touch(rec.id)
            if (user := await uow.users.get(rec.user_id)) is not None:
                return AuthenticatedUser.from_model(user, auth_method="api_key")
            break
    raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid or revoked API key.")


async def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
    access_token: Annotated[str | None, Cookie()] = None,
    manus_access_token: Annotated[str | None, Cookie()] = None,
    uow: Annotated[Any, Depends(get_uow)] = None,
    settings: Annotated[Settings | None, Depends(get_app_settings)] = None,
) -> AuthenticatedUser:
    """Resolve authenticated user via JWT, API key, or non-prod dev bypass."""
    cfg = settings if isinstance(settings, Settings) else get_app_settings()
    token = extract_bearer_token(authorization, access_token or manus_access_token)
    uow_ok = uow if hasattr(uow, "users") else None

    if token is None:
        if not is_dev_bypass_allowed(cfg):
            raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Authentication required.")
        if uow_ok and (dev := await uow_ok.users.get(DEV_USER_ID)) is not None:
            return AuthenticatedUser.from_model(dev, auth_method="dev_bypass")
        return AuthenticatedUser(
            id=DEV_USER_ID,
            email=DEV_USER_EMAIL,
            name="Dev User",
            plan_id="pro",
            locale=cfg.default_locale,
            auth_method="dev_bypass",
        )

    if token.count(".") == 2:
        claims = JwtTokenManager(secret=_require_jwt_secret(cfg)).verify_token(
            token, expected_type="access"
        )
        if uow_ok is not None:
            if (db_user := await uow_ok.users.get(claims.sub)) is None:
                raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "User not found.")
            return AuthenticatedUser.from_model(db_user, auth_method="jwt")
        ex = claims.extra
        return AuthenticatedUser(
            id=claims.sub,
            email=str(ex.get("email", "")),
            name=str(ex.get("name", "")),
            plan_id=str(ex.get("plan_id", "free")),
            locale=str(ex.get("locale", cfg.default_locale)),
            role=str(ex.get("role", "user")),
        )

    if uow_ok is None:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "DB required for API key auth.")
    return await _authenticate_api_key(token, uow=uow_ok, settings=cfg)


def require_admin(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> AuthenticatedUser:
    """Ensure the authenticated principal carries the admin role."""
    if user.role != "admin":
        raise AppError(ErrorCode.AUTH_FORBIDDEN, "Administrator privileges required.")
    return user
