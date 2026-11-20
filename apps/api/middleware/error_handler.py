"""Global API error mapping middleware and FastAPI exception handler registrar.

Callers: apps.api.main, API routers/tests.
Constraints: Maps errors to ErrorResponse JSON without stack trace leakage.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable, MutableMapping, Sequence
from typing import Any

from pydantic import ValidationError

from apps.api.middleware.request_id import get_current_request_id
from packages.contracts.api import ErrorResponse
from packages.contracts.errors import AppError, ErrorCode, get_http_status

logger = logging.getLogger(__name__)

ASGIApp = Callable[
    [
        MutableMapping[str, Any],
        Callable[[], Awaitable[Any]],
        Callable[[Any], Awaitable[None]],
    ],
    Awaitable[None],
]

_HTTP_STATUS_CODE_MAP: dict[int, ErrorCode] = {
    400: ErrorCode.VALIDATION_ERROR,
    401: ErrorCode.AUTH_UNAUTHORIZED,
    402: ErrorCode.QUOTA_EXCEEDED,
    403: ErrorCode.AUTH_FORBIDDEN,
    404: ErrorCode.NOT_FOUND_TASK,
    409: ErrorCode.INVALID_TRANSITION,
    422: ErrorCode.VALIDATION_ERROR,
    429: ErrorCode.RATE_LIMITED,
    503: ErrorCode.SANDBOX_UNAVAILABLE,
    504: ErrorCode.TOOL_TIMEOUT,
}


def http_status_to_error_code(status_code: int) -> ErrorCode:
    """Map standard HTTP status codes cleanly onto canonical ErrorCode members."""
    if status_code in _HTTP_STATUS_CODE_MAP:
        return _HTTP_STATUS_CODE_MAP[status_code]
    return (
        ErrorCode.VALIDATION_ERROR
        if 400 <= status_code < 500
        else ErrorCode.INTERNAL_ERROR
    )


def _safe_validation_items(errors: Sequence[Any]) -> list[dict[str, Any]]:
    sanitized: list[dict[str, Any]] = []
    for err in errors:
        if isinstance(err, dict):
            sanitized.append(
                {
                    "loc": [str(part) for part in err.get("loc", ())],
                    "msg": str(err.get("msg", "Invalid input")),
                    "type": str(err.get("type", "value_error")),
                }
            )
        else:
            sanitized.append({"msg": "Invalid input"})
    return sanitized


def app_error_to_payload(
    exc: AppError, *, request_id: str | None = None
) -> tuple[int, dict[str, Any]]:
    """Serialize an AppError into HTTP status and canonical ErrorResponse dict."""
    body = ErrorResponse(
        code=exc.code,
        message=exc.message,
        retryable=exc.retryable,
        hint=exc.hint,
        request_id=exc.request_id or request_id or get_current_request_id(),
        details=dict(exc.details),
    )
    return exc.http_status, body.model_dump(mode="json")


def validation_error_to_payload(
    errors: Sequence[Any], *, request_id: str | None = None
) -> tuple[int, dict[str, Any]]:
    """Serialize validation failures into HTTP 422 and canonical ErrorResponse dict."""
    status = get_http_status(ErrorCode.VALIDATION_ERROR)
    body = ErrorResponse(
        code=ErrorCode.VALIDATION_ERROR,
        message="Request validation failed.",
        retryable=False,
        request_id=request_id or get_current_request_id(),
        details={"errors": _safe_validation_items(errors)},
    )
    return status, body.model_dump(mode="json")


def unhandled_error_to_payload(
    *, request_id: str | None = None
) -> tuple[int, dict[str, Any]]:
    """Return opaque HTTP 500 ErrorResponse without leaking exception or tracebacks."""
    body = ErrorResponse(
        code=ErrorCode.INTERNAL_ERROR,
        message="An internal server error occurred.",
        retryable=False,
        request_id=request_id or get_current_request_id(),
        details={},
    )
    return get_http_status(ErrorCode.INTERNAL_ERROR), body.model_dump(mode="json")


def exception_to_payload(
    exc: BaseException, *, request_id: str | None = None
) -> tuple[int, dict[str, Any]]:
    """Translate any raised exception into HTTP status and ErrorResponse payload."""
    if isinstance(exc, AppError):
        return app_error_to_payload(exc, request_id=request_id)
    if isinstance(exc, ValidationError):
        return validation_error_to_payload(exc.errors(), request_id=request_id)

    status_attr = getattr(exc, "status_code", None)
    if isinstance(status_attr, int):
        detail = getattr(exc, "detail", None)
        msg = (
            detail
            if isinstance(detail, str) and detail and status_attr < 500
            else "Request failed."
            if status_attr < 500
            else "An internal server error occurred."
        )
        body = ErrorResponse(
            code=http_status_to_error_code(status_attr),
            message=msg,
            retryable=status_attr >= 500,
            request_id=request_id or get_current_request_id(),
            details={},
        )
        return status_attr, body.model_dump(mode="json")

    logger.exception("Unhandled API exception captured by ErrorHandler", exc_info=exc)
    return unhandled_error_to_payload(request_id=request_id)


def _scope_request_id(scope: MutableMapping[str, Any]) -> str | None:
    state = scope.get("state")
    if isinstance(state, MutableMapping):
        val = state.get("request_id")
        if isinstance(val, str) and val:
            return val
    return get_current_request_id()


class ErrorHandlerMiddleware:
    """Pure ASGI middleware mapping errors onto canonical ErrorResponse JSON."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self,
        scope: MutableMapping[str, Any],
        receive: Callable[[], Awaitable[Any]],
        send: Callable[[Any], Awaitable[None]],
    ) -> None:
        """Catch HTTP exceptions and render canonical JSON without trace leaks."""
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def guarded_send(message: MutableMapping[str, Any]) -> None:
            nonlocal response_started
            if message.get("type") == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, guarded_send)
        except Exception as exc:
            if response_started:
                logger.exception("Exception after HTTP response started", exc_info=exc)
                return
            req_id = _scope_request_id(scope)
            status_code, payload = exception_to_payload(exc, request_id=req_id)
            raw = json.dumps(payload).encode("utf-8")
            headers: list[tuple[bytes, bytes]] = [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(raw)).encode("ascii")),
            ]
            if req_id:
                headers.append((b"x-request-id", req_id.encode("latin-1")))
            await send(
                {
                    "type": "http.response.start",
                    "status": status_code,
                    "headers": headers,
                }
            )
            await send({"type": "http.response.body", "body": raw, "more_body": False})


def register_exception_handlers(app: Any) -> None:
    """Attach canonical JSON exception handlers onto a FastAPI application."""
    try:
        from fastapi.exceptions import RequestValidationError
        from fastapi.responses import JSONResponse
        from starlette.exceptions import HTTPException as StarletteHTTPException
    except ImportError:  # pragma: no cover
        return

    def _make_handler(fn: Callable[[Any, Any], JSONResponse]) -> Any:
        async def _handler(request: Any, exc: Any) -> JSONResponse:
            return fn(request, exc)

        return _handler

    def _from_exception(request: Any, exc: BaseException) -> JSONResponse:
        req_id = getattr(getattr(request, "state", None), "request_id", None)
        status, payload = exception_to_payload(exc, request_id=req_id)
        return JSONResponse(status_code=status, content=payload)

    def _from_validation(request: Any, exc: RequestValidationError) -> JSONResponse:
        req_id = getattr(getattr(request, "state", None), "request_id", None)
        status, payload = validation_error_to_payload(exc.errors(), request_id=req_id)
        return JSONResponse(status_code=status, content=payload)

    app.add_exception_handler(AppError, _make_handler(_from_exception))
    app.add_exception_handler(RequestValidationError, _make_handler(_from_validation))
    app.add_exception_handler(StarletteHTTPException, _make_handler(_from_exception))
    app.add_exception_handler(Exception, _make_handler(_from_exception))


__all__ = [
    "ErrorHandlerMiddleware",
    "app_error_to_payload",
    "exception_to_payload",
    "http_status_to_error_code",
    "register_exception_handlers",
    "unhandled_error_to_payload",
    "validation_error_to_payload",
]
