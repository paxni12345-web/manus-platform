"""Unit tests for apps.api.app_factory FastAPI assembly and OpenAPI export."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Any

import pytest

from apps.api.app_factory import create_app
from packages.config.settings import Settings, clear_settings_cache
from packages.contracts.version import CONTRACT_VERSION


@asynccontextmanager
async def _noop_lifespan(_app: Any) -> Any:
    yield


def test_create_app_generates_complete_openapi_schema(
    test_settings: Settings,
) -> None:
    """create_app wires every core router and produces valid OpenAPI JSON."""
    app = create_app(test_settings, lifespan=_noop_lifespan)
    schema = app.openapi()

    assert schema["info"]["version"] == CONTRACT_VERSION
    paths = set(schema["paths"].keys())
    expected_paths = {
        "/healthz",
        "/readyz",
        "/v1/tasks",
        "/v1/tasks/{task_id}",
        "/v1/tasks/{task_id}/cancel",
        "/v1/tasks/{task_id}/messages",
        "/v1/tasks/{task_id}/events",
        "/v1/tasks/{task_id}/replay",
        "/v1/files/{file_id}",
        "/v1/uploads",
        "/v1/share/{token}",
        "/v1/auth/refresh",
        "/v1/me",
    }
    assert expected_paths.issubset(paths)


def test_create_app_without_env_allows_openapi_generation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """create_app(None) works for offline OpenAPI export without DATABASE_URL."""
    clear_settings_cache()
    monkeypatch.delenv("DATABASE_URL", raising=False)
    app = create_app(lifespan=_noop_lifespan)
    schema = app.openapi()
    assert "/v1/tasks" in schema["paths"]
    clear_settings_cache()


async def test_middleware_stack_adds_security_cors_and_request_id_headers(
    test_settings: Settings,
    async_client_factory: Callable[[Any], Any],
) -> None:
    """CORS preflight, Request-ID, and defensive headers work end-to-end."""
    app = create_app(test_settings, lifespan=_noop_lifespan)
    async with async_client_factory(app) as client:
        res = await client.get(
            "/healthz",
            headers={"Origin": "http://localhost:3000"},
        )
        assert res.status_code == 200
        assert res.headers.get("x-request-id")
        assert res.headers.get("x-content-type-options") == "nosniff"
        assert res.headers.get("access-control-allow-origin") == "http://localhost:3000"

        preflight = await client.options(
            "/v1/tasks",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert preflight.status_code in {200, 204}
        assert (
            preflight.headers.get("access-control-allow-origin")
            == "http://localhost:3000"
        )
