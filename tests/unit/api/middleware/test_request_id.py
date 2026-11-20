"""Unit tests for apps.api.middleware.request_id propagation and ID generation.

Verifies incoming request ID validation, fallback generation for missing or malformed
headers, contextvar binding during request execution, and response header echoing.
"""

from __future__ import annotations

import httpx
import pytest
from fastapi import FastAPI, Request

from apps.api.middleware.request_id import (
    REQUEST_ID_HEADER,
    RequestIdMiddleware,
    get_current_request_id,
    sanitize_request_id,
)


def test_sanitize_request_id_accepts_valid_and_replaces_invalid() -> None:
    assert sanitize_request_id("req-123_ABC.456") == "req-123_ABC.456"
    assert sanitize_request_id("  trace-id-001  ") == "trace-id-001"

    # Missing, empty, control chars, spaces, or overly long strings yield hex IDs.
    for invalid in (None, "", "   ", "bad id with spaces", "bad\r\nid", "x" * 129):
        generated = sanitize_request_id(invalid)
        assert len(generated) == 32
        assert generated.isalnum()


@pytest.mark.asyncio
async def test_request_id_middleware_echoes_and_generates_header() -> None:
    app = FastAPI()
    app.add_middleware(RequestIdMiddleware)

    @app.get("/echo-id")
    async def _echo(request: Request) -> dict[str, str | None]:
        return {
            "context_id": get_current_request_id(),
            "state_id": getattr(request.state, "request_id", None),
            "header_id": request.headers.get("x-request-id"),
        }

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        # 1. Provided valid X-Request-ID is preserved in context, state, and response.
        res_custom = await client.get(
            "/echo-id", headers={REQUEST_ID_HEADER: "client-req-42"}
        )
        assert res_custom.status_code == 200
        assert res_custom.headers[REQUEST_ID_HEADER] == "client-req-42"
        assert res_custom.json() == {
            "context_id": "client-req-42",
            "state_id": "client-req-42",
            "header_id": "client-req-42",
        }

        # 2. Missing X-Request-ID generates a new ID and returns it in the response.
        res_gen = await client.get("/echo-id")
        assert res_gen.status_code == 200
        generated_id = res_gen.headers[REQUEST_ID_HEADER]
        assert len(generated_id) == 32
        assert res_gen.json() == {
            "context_id": generated_id,
            "state_id": generated_id,
            "header_id": generated_id,
        }

        # 3. Malformed X-Request-ID is replaced with a safe generated ID.
        res_bad = await client.get(
            "/echo-id", headers={REQUEST_ID_HEADER: "invalid space/slash"}
        )
        assert res_bad.status_code == 200
        sanitized_id = res_bad.headers[REQUEST_ID_HEADER]
        assert sanitized_id != "invalid space/slash"
        assert len(sanitized_id) == 32

    # ContextVar is reset outside request lifecycle.
    assert get_current_request_id() is None
