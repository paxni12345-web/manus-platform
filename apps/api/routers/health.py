"""Liveness and dependency readiness endpoints with search provider status.

Exposes unauthenticated ``GET /healthz`` and ``GET /readyz`` probes checking
database, Redis, S3 connectivity, and sanitized search provider configuration.
"""

from __future__ import annotations

import asyncio
from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from packages.config.settings import Settings, get_settings
from packages.contracts.api import (
    HealthResponse,
    ReadinessResponse,
    SearchProviderStatus,
)
from packages.contracts.version import CONTRACT_VERSION
from packages.db.engine import ping as ping_db
from packages.observability import ReadinessCheckRegistry, capture_exception

router = APIRouter(tags=["health"])


def build_search_provider_status(settings: Settings) -> SearchProviderStatus:
    """Summarize search provider mode without leaking endpoint URLs or keys."""
    search = settings.search
    has_searxng = bool(search.searxng_url and str(search.searxng_url).strip())
    has_brave = bool(search.brave_search_api_key)
    has_tavily = bool(search.tavily_api_key)
    has_serper = bool(search.serper_api_key)
    has_paid = has_brave or has_tavily or has_serper
    fallback_available = has_paid or bool(search.enable_ddg_fallback)

    if has_searxng:
        primary = "searxng"
        mode = "searxng"
    elif has_brave:
        primary = "brave"
        mode = "paid_fallback"
    elif has_tavily:
        primary = "tavily"
        mode = "paid_fallback"
    elif has_serper:
        primary = "serper"
        mode = "paid_fallback"
    elif search.enable_ddg_fallback:
        primary = "ddg"
        mode = "ddg_fallback"
    else:
        primary = "none"
        mode = "disabled"

    return SearchProviderStatus(
        primary=primary,
        mode=mode,
        fallback_available=fallback_available,
    )


async def _check_db(request: Request) -> bool:
    """Verify database connectivity using ``app.state.db_engine``."""
    override = getattr(request.app.state, "health_checks", None)
    if isinstance(override, dict) and "db" in override:
        return bool(await override["db"]())
    engine = getattr(request.app.state, "db_engine", None)
    if engine is None:
        return False
    return await ping_db(engine)


async def _check_redis(request: Request) -> bool:
    """Verify Redis connectivity via ``ping()`` on ``app.state.redis``."""
    override = getattr(request.app.state, "health_checks", None)
    if isinstance(override, dict) and "redis" in override:
        return bool(await override["redis"]())
    redis = getattr(request.app.state, "redis", None)
    if redis is None or not hasattr(redis, "ping"):
        return False
    try:
        res = redis.ping()
        if hasattr(res, "__await__"):
            res = await res
        return bool(res)
    except Exception as exc:
        capture_exception(exc)
        return False


async def _check_s3(request: Request, settings: Settings) -> bool:
    """Verify S3/MinIO bucket reachability via ``head_bucket``."""
    override = getattr(request.app.state, "health_checks", None)
    if isinstance(override, dict) and "s3" in override:
        return bool(await override["s3"]())
    s3_handle = getattr(request.app.state, "s3_client", None)
    if s3_handle is None:
        return False
    if hasattr(s3_handle, "ping") and callable(s3_handle.ping):
        res = s3_handle.ping()
        return bool(await res if hasattr(res, "__await__") else res)

    bucket = str(getattr(s3_handle, "bucket", "") or settings.s3.bucket)
    client = getattr(s3_handle, "client", s3_handle)
    head_bucket = getattr(client, "head_bucket", None)
    if not callable(head_bucket):
        return False
    try:
        call_res = head_bucket(Bucket=bucket)
        if hasattr(call_res, "__await__"):
            await call_res
        elif not asyncio.iscoroutine(call_res):
            return True
        return True
    except Exception as exc:
        capture_exception(exc)
        return False


def _resolve_settings(request: Request) -> Settings:
    """Return attached app settings or fall back to process settings."""
    attached = getattr(request.app.state, "settings", None)
    if isinstance(attached, Settings):
        return attached
    return get_settings()


@router.get("/healthz", response_model=HealthResponse)
async def healthz() -> HealthResponse:
    """Return lightweight liveness probe payload."""
    return HealthResponse(status="ok", version=CONTRACT_VERSION)


@router.get("/readyz", response_model=ReadinessResponse)
async def readyz(request: Request) -> ReadinessResponse | JSONResponse:
    """Run readiness checks for DB, Redis, S3 and report search mode."""
    settings = _resolve_settings(request)
    registry = ReadinessCheckRegistry(default_timeout_s=2.0)
    registry.register("db", lambda: _check_db(request), critical=True)
    registry.register("redis", lambda: _check_redis(request), critical=True)
    registry.register("s3", lambda: _check_s3(request, settings), critical=True)

    report = await registry.check_all(parallel=True)
    checks = {name: result.healthy for name, result in report.checks.items()}
    status_val: Literal["ready", "degraded", "unavailable"] = report.status
    body = ReadinessResponse(
        status=status_val,
        checks=checks,
        search=build_search_provider_status(settings),
    )
    if not report.ready:
        return JSONResponse(status_code=503, content=body.model_dump(mode="json"))
    return body


__all__ = ["build_search_provider_status", "router"]
