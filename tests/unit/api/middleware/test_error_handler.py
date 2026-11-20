"""Unit tests for apps.api.middleware.error_handler status and trace masking.

Verifies every ErrorCode maps to its canonical HTTP status, AppError and validation
errors serialize to ErrorResponse JSON, and unhandled errors leak zero stack traces.
"""

from __future__ import annotations

import httpx
import pytest
from fastapi import FastAPI
from pydantic import BaseModel

from apps.api.middleware.error_handler import (
    ErrorHandlerMiddleware,
    app_error_to_payload,
    exception_to_payload,
    http_status_to_error_code,
    register_exception_handlers,
)
from apps.api.middleware.request_id import RequestIdMiddleware
from packages.contracts.errors import (
    ERROR_HTTP_STATUS,
    ERROR_RETRYABLE,
    AppError,
    ErrorCode,
    get_http_status,
    is_retryable_error,
)


class _ItemPayload(BaseModel):
    count: int


def test_every_error_code_maps_to_canonical_http_status_table() -> None:
    for code in ErrorCode:
        err = AppError(code, f"Test {code.value}", request_id="req-table-1")
        status_code, payload = app_error_to_payload(err)
        assert status_code == ERROR_HTTP_STATUS[code]
        assert status_code == get_http_status(code)
        assert payload["code"] == code.value
        assert payload["retryable"] == ERROR_RETRYABLE[code]
        assert payload["retryable"] == is_retryable_error(code)
        assert payload["request_id"] == "req-table-1"

    assert http_status_to_error_code(401) == ErrorCode.AUTH_UNAUTHORIZED
    assert http_status_to_error_code(402) == ErrorCode.QUOTA_EXCEEDED
    assert http_status_to_error_code(403) == ErrorCode.AUTH_FORBIDDEN
    assert http_status_to_error_code(404) == ErrorCode.NOT_FOUND_TASK
    assert http_status_to_error_code(429) == ErrorCode.RATE_LIMITED
    assert http_status_to_error_code(418) == ErrorCode.VALIDATION_ERROR
    assert http_status_to_error_code(502) == ErrorCode.INTERNAL_ERROR


@pytest.mark.asyncio
async def test_error_handler_middleware_and_fastapi_handlers_hide_stack_traces() -> (
    None
):
    app = FastAPI()
    register_exception_handlers(app)
    app.add_middleware(ErrorHandlerMiddleware)
    app.add_middleware(RequestIdMiddleware)

    @app.get("/app-error")
    async def _raise_app_error() -> None:
        raise AppError(
            ErrorCode.QUOTA_EXCEEDED,
            "Monthly budget reached.",
            hint="Upgrade plan.",
            details={"limit_usd": 5},
        )

    @app.post("/validate")
    async def _validate(body: _ItemPayload) -> dict[str, int]:
        return {"count": body.count}

    @app.get("/crash")
    async def _crash() -> None:
        raise RuntimeError("secret-db-password-in-stack-trace")

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        res_app = await client.get("/app-error", headers={"X-Request-ID": "req-err-1"})
        assert res_app.status_code == 402
        body_app = res_app.json()
        assert body_app["code"] == ErrorCode.QUOTA_EXCEEDED.value
        assert body_app["hint"] == "Upgrade plan."
        assert body_app["request_id"] == "req-err-1"
        assert body_app["details"] == {"limit_usd": 5}

        res_val = await client.post("/validate", json={"count": "not-an-int"})
        assert res_val.status_code == 422
        body_val = res_val.json()
        assert body_val["code"] == ErrorCode.VALIDATION_ERROR.value
        assert body_val["details"]["errors"][0]["loc"] == ["body", "count"]

        res_crash = await client.get("/crash", headers={"X-Request-ID": "req-500"})
        assert res_crash.status_code == 500
        body_crash = res_crash.json()
        assert body_crash["code"] == ErrorCode.INTERNAL_ERROR.value
        assert body_crash["message"] == "An internal server error occurred."
        assert body_crash["request_id"] == "req-500"
        assert "secret-db-password" not in res_crash.text
        assert "Traceback" not in res_crash.text

    status_500, payload_500 = exception_to_payload(
        ValueError("internal-secret"), request_id="req-direct"
    )
    assert status_500 == 500
    assert "internal-secret" not in str(payload_500)
