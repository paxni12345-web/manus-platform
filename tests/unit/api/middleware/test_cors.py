"""Unit tests for apps.api.middleware.cors allowlist enforcement and preflight handling.

Verifies exact origin matching against Settings.cors_origins, rejection of disallowed
or wildcard origins on preflight OPTIONS (403), and header injection on allowed origins.
"""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from apps.api.middleware.cors import (
    CorsMiddleware,
    create_cors_config,
    is_origin_allowed,
    normalize_origin,
)
from packages.config.settings import Settings


def test_origin_normalization_and_strict_allowlist_matching(
    deterministic_env: Any,
) -> None:
    _ = deterministic_env
    assert normalize_origin(" https://app.manus.local/ ") == "https://app.manus.local"
    allowlist = ["http://localhost:3000", "https://app.manus.local/"]

    assert is_origin_allowed("http://localhost:3000", allowlist) is True
    assert is_origin_allowed("https://app.manus.local", allowlist) is True
    assert is_origin_allowed("https://evil.example.com", allowlist) is False
    assert is_origin_allowed("*", ["*"]) is False
    assert is_origin_allowed(None, allowlist) is False

    cfg = create_cors_config(Settings())
    assert cfg["allow_credentials"] is True
    assert "X-Request-ID" in cfg["expose_headers"]


@pytest.mark.asyncio
async def test_cors_middleware_allows_configured_origin_and_rejects_unlisted(
    deterministic_env: Any,
) -> None:
    _ = deterministic_env
    app = FastAPI()
    app.add_middleware(
        CorsMiddleware,
        allow_origins=["http://localhost:3000", "https://console.manus.local"],
        settings=Settings(),
    )

    @app.get("/ping")
    async def _ping() -> dict[str, str]:
        return {"status": "ok"}

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        # 1. Allowed preflight OPTIONS returns 204 with CORS headers.
        pre_ok = await client.options(
            "/ping", headers={"Origin": "http://localhost:3000"}
        )
        assert pre_ok.status_code == 204
        assert pre_ok.headers["access-control-allow-origin"] == "http://localhost:3000"
        assert pre_ok.headers["access-control-allow-credentials"] == "true"

        # 2. Disallowed preflight OPTIONS is rejected with 403 and no allow-origin.
        pre_bad = await client.options(
            "/ping", headers={"Origin": "https://attacker.example.com"}
        )
        assert pre_bad.status_code == 403
        assert "access-control-allow-origin" not in pre_bad.headers

        # 3. Allowed GET request sets Access-Control-Allow-Origin and Expose-Headers.
        get_ok = await client.get(
            "/ping", headers={"Origin": "https://console.manus.local"}
        )
        assert get_ok.status_code == 200
        assert (
            get_ok.headers["access-control-allow-origin"]
            == "https://console.manus.local"
        )
        assert "X-Request-ID" in get_ok.headers["access-control-expose-headers"]

        # 4. Disallowed GET request omits Access-Control-Allow-Origin.
        get_bad = await client.get(
            "/ping", headers={"Origin": "https://attacker.example.com"}
        )
        assert get_bad.status_code == 200
        assert "access-control-allow-origin" not in get_bad.headers
        assert get_bad.headers["vary"] == "Origin"
