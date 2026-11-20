"""FastAPI application lifespan managing DB, Redis, HTTP, S3, and observability.

Initializes shared connection pools and attaches them to ``app.state`` on
startup, then closes every opened resource safely during shutdown.
"""

from __future__ import annotations

import contextlib
import importlib
from collections.abc import AsyncIterator, Callable
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

import httpx
from fastapi import FastAPI

from apps.api.deps import S3ClientHandle
from packages.config.settings import Settings, get_settings
from packages.db.engine import (
    close_engine,
    create_db_engine,
    create_session_factory,
)
from packages.observability import (
    ObservabilityBundle,
    capture_exception,
    get_logger,
    setup_observability,
)

logger = get_logger("apps.api.lifespan")

EngineFactory = Callable[[Settings], Any]
RedisFactory = Callable[[Settings], Any]
HttpFactory = Callable[[Settings], Any]
S3Factory = Callable[[Settings, AsyncExitStack], Any]


@dataclass
class ApiResources:
    """Container holding API process-scoped clients and lifecycle handles."""

    settings: Settings
    db_engine: Any = None
    session_factory: Any = None
    redis: Any = None
    http_client: Any = None
    s3_client: Any = None
    observability: ObservabilityBundle | None = None
    exit_stack: AsyncExitStack = field(default_factory=AsyncExitStack)


def _default_redis_factory(settings: Settings) -> Any:
    """Construct async Redis client from ``Settings.redis``."""
    redis_mod = importlib.import_module("redis.asyncio")
    pwd = (
        settings.redis.password.get_secret_value() if settings.redis.password else None
    )
    return redis_mod.from_url(
        settings.redis.url,
        password=pwd,
        max_connections=settings.redis.max_connections,
        decode_responses=True,
    )


def _default_http_factory(settings: Settings) -> httpx.AsyncClient:
    """Construct shared outbound ``httpx.AsyncClient``."""
    _ = settings
    return httpx.AsyncClient(timeout=httpx.Timeout(10.0))


def _default_s3_handle(settings: Settings, client: Any = None) -> S3ClientHandle:
    """Build ``S3ClientHandle`` populated from ``Settings.s3``."""
    s3 = settings.s3
    return S3ClientHandle(
        bucket=s3.bucket, region=s3.region, endpoint_url=s3.endpoint_url, client=client
    )


async def _default_s3_factory(settings: Settings, stack: AsyncExitStack) -> Any:
    """Construct S3 client via aiobotocore when available, else S3ClientHandle."""
    s3 = settings.s3
    conn = {
        "region_name": s3.region,
        "endpoint_url": s3.endpoint_url,
        "aws_access_key_id": s3.access_key_id.get_secret_value()
        if s3.access_key_id
        else "",
        "aws_secret_access_key": s3.secret_access_key.get_secret_value()
        if s3.secret_access_key
        else "",
    }
    try:
        aioboto = importlib.import_module("aiobotocore.session")
        client = await stack.enter_async_context(
            aioboto.get_session().create_client("s3", **conn)
        )
        return _default_s3_handle(settings, client)
    except ImportError:
        b3: Any = None
        with contextlib.suppress(ImportError):
            b3 = importlib.import_module("boto3").client("s3", **conn)
        return _default_s3_handle(settings, b3)


async def _maybe_await(value: Any) -> Any:
    """Await ``value`` when awaitable, otherwise return it as-is."""
    if value is not None and hasattr(value, "__await__"):
        return await value
    return value


async def _safe_close(name: str, target: Any) -> None:
    """Close/dispose a single resource safely without hiding sibling cleanups."""
    if target is None:
        return
    try:
        if hasattr(target, "aclose") and callable(target.aclose):
            await _maybe_await(target.aclose())
        elif hasattr(target, "dispose") and callable(target.dispose):
            await _maybe_await(target.dispose())
        elif hasattr(target, "close") and callable(target.close):
            await _maybe_await(target.close())
    except Exception as exc:
        capture_exception(exc)
        logger.warning("resource_close_failed", extra={"resource": name})


def _set_app_state(app: FastAPI, res: ApiResources | None) -> None:
    """Attach initialized resources onto ``app.state`` or clear them on close."""
    attrs = (
        "db_engine",
        "session_factory",
        "redis",
        "http_client",
        "s3_client",
        "resources",
    )
    if res is None:
        for attr in attrs:
            setattr(app.state, attr, None)
        return
    app.state.settings = res.settings
    app.state.observability = res.observability
    app.state.db_engine = res.db_engine
    app.state.session_factory = res.session_factory
    app.state.redis = res.redis
    app.state.http_client = res.http_client
    app.state.s3_client = res.s3_client
    app.state.resources = res


async def init_api_resources(
    app: FastAPI,
    settings: Settings | None = None,
    *,
    engine_factory: EngineFactory | None = None,
    redis_factory: RedisFactory | None = None,
    http_factory: HttpFactory | None = None,
    s3_factory: S3Factory | None = None,
) -> ApiResources:
    """Initialize DB, Redis, HTTP, S3, and observability for the FastAPI app."""
    cfg = settings or get_settings()
    obs = setup_observability(cfg, service_name=cfg.app_name)
    stack = AsyncExitStack()
    resources = ApiResources(settings=cfg, observability=obs, exit_stack=stack)
    try:
        db_fn = engine_factory or (lambda c: create_db_engine(db_settings=c.db))
        resources.db_engine = engine = db_fn(cfg)
        resources.session_factory = (
            create_session_factory(engine) if engine is not None else None
        )
        resources.redis = await _maybe_await(
            (redis_factory or _default_redis_factory)(cfg)
        )
        resources.http_client = await _maybe_await(
            (http_factory or _default_http_factory)(cfg)
        )
        resources.s3_client = await _maybe_await(
            (s3_factory or _default_s3_factory)(cfg, stack)
        )
    except Exception:
        await close_api_resources(resources, app)
        raise
    _set_app_state(app, resources)
    return resources


async def close_api_resources(
    resources: ApiResources, app: FastAPI | None = None
) -> None:
    """Close every API resource safely in reverse initialization order."""
    await _safe_close("http_client", resources.http_client)
    inner_s3 = getattr(resources.s3_client, "client", None)
    await _safe_close("s3_client", resources.s3_client)
    if inner_s3 is not None and inner_s3 is not resources.s3_client:
        await _safe_close("s3_inner_client", inner_s3)
    await _safe_close("exit_stack", resources.exit_stack)
    await _safe_close("redis", resources.redis)
    if resources.db_engine is not None:
        try:
            await close_engine(resources.db_engine)
        except Exception:
            await _safe_close("db_engine", resources.db_engine)
    if app is not None:
        _set_app_state(app, None)


def create_lifespan(
    settings: Settings | None = None,
    *,
    engine_factory: EngineFactory | None = None,
    redis_factory: RedisFactory | None = None,
    http_factory: HttpFactory | None = None,
    s3_factory: S3Factory | None = None,
) -> Callable[[FastAPI], Any]:
    """Build a FastAPI lifespan context manager for API startup and shutdown."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app_settings = settings or getattr(app.state, "settings", None)
        resources = await init_api_resources(
            app,
            app_settings,
            engine_factory=engine_factory,
            redis_factory=redis_factory,
            http_factory=http_factory,
            s3_factory=s3_factory,
        )
        try:
            yield
        finally:
            await close_api_resources(resources, app)

    return lifespan


__all__ = [
    "ApiResources",
    "close_api_resources",
    "create_lifespan",
    "init_api_resources",
]
