"""Pure ASGI3 observability middleware for Request ID, tracing, and access logs.

Callers: packages/observability/__init__.py, apps/api/main.py, FastAPI/Starlette apps.
Constraints: Streaming-safe (zero SSE buffering), zero hard FastAPI dep; < 250 LOC.
"""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable, Iterable, MutableMapping
from typing import Any, Final

from packages.contracts.common import new_ulid
from packages.observability.context import bind_context, get_request_id
from packages.observability.logging import get_logger
from packages.observability.tracing import extract_trace_context, start_span

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

REQUEST_ID_HEADER: Final[str] = "x-request-id"
TRACE_ID_HEADER: Final[str] = "x-trace-id"
_LOG = get_logger("manus.http")


def _extract_headers(scope: Scope) -> dict[str, str]:
    raw_headers: Iterable[tuple[bytes, bytes]] = scope.get("headers") or ()
    out: dict[str, str] = {}
    for raw_k, raw_v in raw_headers:
        out[raw_k.decode("latin1").lower()] = raw_v.decode("latin1")
    return out


def _upsert_header(
    headers: list[tuple[bytes, bytes]], name: str, value: str
) -> list[tuple[bytes, bytes]]:
    key_b = name.lower().encode("latin1")
    val_b = value.encode("latin1")
    filtered = [(k, v) for k, v in headers if k.lower() != key_b]
    filtered.append((key_b, val_b))
    return filtered


class ObservabilityMiddleware:
    """ASGI3 middleware binding `X-Request-ID`, trace spans, and access logs."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        skip_paths: Iterable[str] = ("/health", "/healthz", "/metrics"),
        log_requests: bool = True,
    ) -> None:
        self.app = app
        self._skip_paths = frozenset(skip_paths)
        self._log_requests = log_requests

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Process HTTP request with correlation context, span, and response headers."""
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        headers = _extract_headers(scope)
        raw_req_id = (headers.get(REQUEST_ID_HEADER) or "").strip()
        req_id = raw_req_id or get_request_id() or new_ulid()
        parent_tid, parent_sid = extract_trace_context(headers)
        method = str(scope.get("method", "GET")).upper()
        path = str(scope.get("path", "/"))
        client = scope.get("client")
        client_ip = client[0] if isinstance(client, tuple | list) and client else None
        status_code = 500
        started = time.perf_counter()

        span_attrs: dict[str, Any] = {"http.method": method, "http.path": path}
        with start_span(
            f"http.{method.lower()}",
            attributes=span_attrs,
            parent_trace_id=parent_tid,
            parent_span_id=parent_sid,
        ) as span:
            with bind_context(request_id=req_id, trace_id=span.trace_id):

                async def send_wrapper(message: Message) -> None:
                    nonlocal status_code
                    if message.get("type") == "http.response.start":
                        status_code = int(message.get("status", 200))
                        hdrs = list(message.get("headers") or ())
                        hdrs = _upsert_header(hdrs, "X-Request-ID", req_id)
                        hdrs = _upsert_header(hdrs, "X-Trace-ID", span.trace_id)
                        message = {**message, "headers": hdrs}
                    await send(message)

                try:
                    await self.app(scope, receive, send_wrapper)
                except BaseException as exc:
                    span.record_exception(exc)
                    raise
                finally:
                    duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
                    span.set_attribute("http.status_code", status_code)
                    if status_code >= 500:
                        span.set_status("error", f"HTTP {status_code}")
                    if self._log_requests and path not in self._skip_paths:
                        _LOG.info(
                            "http.request",
                            method=method,
                            path=path,
                            status_code=status_code,
                            duration_ms=duration_ms,
                            client_ip=client_ip,
                        )


def install_observability_middleware(
    app: Any, *, skip_paths: Iterable[str] = ("/health", "/healthz", "/metrics")
) -> Any:
    """Attach `ObservabilityMiddleware` onto a FastAPI/Starlette application."""
    app.add_middleware(ObservabilityMiddleware, skip_paths=skip_paths)
    return app


__all__ = (
    "ASGIApp",
    "ObservabilityMiddleware",
    "REQUEST_ID_HEADER",
    "TRACE_ID_HEADER",
    "install_observability_middleware",
)
