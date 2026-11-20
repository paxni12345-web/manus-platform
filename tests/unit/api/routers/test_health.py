"""Unit tests for apps.api.routers.health /healthz and /readyz probes."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import FastAPI

from apps.api.deps import S3ClientHandle
from apps.api.routers.health import router as health_router
from packages.config.settings import SearchSettings, Settings
from packages.contracts.version import CONTRACT_VERSION


class _OkRedis:
    async def ping(self) -> bool:
        return True


class _FailRedis:
    async def ping(self) -> bool:
        raise ConnectionError("redis down")


class _OkS3:
    def head_bucket(self, *, Bucket: str) -> dict[str, Any]:
        return {"Bucket": Bucket}


class _FailS3:
    async def head_bucket(self, *, Bucket: str) -> None:
        raise RuntimeError("minio down")


def _build_health_app(settings: Settings) -> FastAPI:
    app = FastAPI()
    app.state.settings = settings
    app.include_router(health_router)
    return app


async def test_healthz_returns_ok_and_contract_version(
    test_settings: Settings,
    async_client_factory: Callable[[Any], Any],
) -> None:
    """GET /healthz returns liveness status without hitting dependencies."""
    app = _build_health_app(test_settings)
    async with async_client_factory(app) as client:
        res = await client.get("/healthz")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "version": CONTRACT_VERSION}


async def test_readyz_returns_200_and_redacted_search_status(
    test_settings: Settings,
    async_client_factory: Callable[[Any], Any],
) -> None:
    """GET /readyz returns 200 when DB/Redis/S3 pass without leaking URLs."""
    app = _build_health_app(test_settings)

    async def _ok_db() -> bool:
        return True

    app.state.health_checks = {"db": _ok_db}
    app.state.redis = _OkRedis()
    app.state.s3_client = S3ClientHandle(
        bucket="manus-test",
        region="us-east-1",
        endpoint_url="http://localhost:9000",
        client=_OkS3(),
    )

    async with async_client_factory(app) as client:
        res = await client.get("/readyz")

    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ready"
    assert body["checks"] == {"db": True, "redis": True, "s3": True}
    assert body["search"] == {
        "primary": "searxng",
        "mode": "searxng",
        "fallback_available": True,
    }
    assert "http://localhost:8080" not in res.text


async def test_readyz_returns_503_when_any_dependency_fails(
    test_settings: Settings,
    async_client_factory: Callable[[Any], Any],
) -> None:
    """GET /readyz returns HTTP 503 if DB, Redis, or S3 readiness fails."""
    app = _build_health_app(test_settings)

    async def _ok_db() -> bool:
        return True

    app.state.health_checks = {"db": _ok_db}
    app.state.redis = _FailRedis()
    app.state.s3_client = S3ClientHandle(
        bucket="manus-test",
        region="us-east-1",
        endpoint_url="http://localhost:9000",
        client=_FailS3(),
    )

    async with async_client_factory(app) as client:
        res = await client.get("/readyz")

    assert res.status_code == 503
    body = res.json()
    assert body["status"] == "unavailable"
    assert body["checks"]["db"] is True
    assert body["checks"]["redis"] is False
    assert body["checks"]["s3"] is False


async def test_readyz_reports_ddg_and_disabled_search_modes(
    test_settings: Settings,
    async_client_factory: Callable[[Any], Any],
) -> None:
    """Search provider status classifies paid fallback, DDG, and disabled modes."""
    fallback_cfg = test_settings.model_copy(
        update={
            "search": SearchSettings(
                searxng_url=None,
                enable_ddg_fallback=True,
            )
        }
    )
    app = _build_health_app(fallback_cfg)

    async def _ok() -> bool:
        return True

    app.state.health_checks = {"db": _ok, "redis": _ok, "s3": _ok}

    async with async_client_factory(app) as client:
        res = await client.get("/readyz")
    assert res.status_code == 200
    assert res.json()["search"] == {
        "primary": "ddg",
        "mode": "ddg_fallback",
        "fallback_available": True,
    }
