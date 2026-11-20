"""Unit tests for apps.api.middleware.security_headers defensive HTTP headers.

Verifies Content-Security-Policy, nosniff, X-Frame-Options: DENY,
Referrer-Policy, Permissions-Policy, and HSTS headers on all HTTP responses.
"""

from __future__ import annotations

import httpx
import pytest
from fastapi import FastAPI, Response

from apps.api.middleware.security_headers import (
    DEFAULT_CSP,
    DEFAULT_HSTS_VALUE,
    DEFAULT_REFERRER_POLICY,
    SecurityHeadersMiddleware,
    build_security_headers,
)


def test_build_security_headers_includes_all_baseline_directives() -> None:
    headers = dict(build_security_headers())
    assert headers[b"content-security-policy"] == DEFAULT_CSP.encode("latin-1")
    assert headers[b"x-content-type-options"] == b"nosniff"
    assert headers[b"x-frame-options"] == b"DENY"
    assert headers[b"referrer-policy"] == DEFAULT_REFERRER_POLICY.encode("latin-1")
    assert b"camera=()" in headers[b"permissions-policy"]
    assert headers[b"strict-transport-security"] == DEFAULT_HSTS_VALUE.encode("latin-1")

    no_hsts = dict(build_security_headers(include_hsts=False))
    assert b"strict-transport-security" not in no_hsts


@pytest.mark.asyncio
async def test_security_headers_middleware_sets_defaults_and_keeps_overrides() -> None:
    app = FastAPI()
    app.add_middleware(SecurityHeadersMiddleware)

    @app.get("/default")
    async def _default() -> dict[str, bool]:
        return {"ok": True}

    @app.get("/custom-csp")
    async def _custom_csp(response: Response) -> dict[str, bool]:
        response.headers["Content-Security-Policy"] = "default-src 'none'"
        return {"ok": True}

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        res = await client.get("/default")
        assert res.status_code == 200
        assert res.headers["x-content-type-options"] == "nosniff"
        assert res.headers["x-frame-options"] == "DENY"
        assert res.headers["content-security-policy"] == DEFAULT_CSP
        assert res.headers["referrer-policy"] == DEFAULT_REFERRER_POLICY
        assert res.headers["strict-transport-security"] == DEFAULT_HSTS_VALUE
        assert "microphone=()" in res.headers["permissions-policy"]

        # Downstream explicit header is preserved without duplication.
        res_custom = await client.get("/custom-csp")
        assert res_custom.status_code == 200
        assert res_custom.headers["content-security-policy"] == "default-src 'none'"
        assert res_custom.headers["x-content-type-options"] == "nosniff"
