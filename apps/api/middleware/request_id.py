"""ASGI middleware propagating X-Request-ID into observability context and responses.

Callers: apps.api.main ASGI middleware stack, apps.api.middleware.error_handler.
Constraints: Pure ASGI middleware (safe for SSE); validates incoming header format.
"""

from __future__ import annotations

import contextlib
import importlib
import re
import uuid
from collections.abc import Awaitable, Callable, MutableMapping
from contextlib import ExitStack
from contextvars import ContextVar
from typing import Any

REQUEST_ID_HEADER = "X-Request-ID"
_REQUEST_ID_HEADER_BYTES = b"x-request-id"
_VALID_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,128}$")

_fallback_request_id: ContextVar[str | None] = ContextVar(
    "api_request_id", default=None
)

ASGIApp = Callable[
    [
        MutableMapping[str, Any],
        Callable[[], Awaitable[Any]],
        Callable[[Any], Awaitable[None]],
    ],
    Awaitable[None],
]


def get_current_request_id() -> str | None:
    """Return active request_id from observability.context or local fallback."""
    with contextlib.suppress(ImportError):
        ctx_mod = importlib.import_module("packages.observability.context")
        getter = getattr(ctx_mod, "get_request_id", None)
        if callable(getter):
            val = getter()
            if isinstance(val, str) and val:
                return val
    return _fallback_request_id.get()


def sanitize_request_id(raw_value: str | None) -> str:
    """Validate incoming X-Request-ID or generate a fresh unique identifier."""
    if raw_value is not None:
        candidate = raw_value.strip()
        if _VALID_REQUEST_ID_RE.fullmatch(candidate):
            return candidate
    return uuid.uuid4().hex


@contextlib.contextmanager
def _bind_request_context(request_id: str) -> Any:
    with ExitStack() as stack:
        token = _fallback_request_id.set(request_id)
        stack.callback(_fallback_request_id.reset, token)
        with contextlib.suppress(ImportError):
            ctx_mod = importlib.import_module("packages.observability.context")
            binder = getattr(ctx_mod, "bind_context", None) or getattr(
                ctx_mod, "bind", None
            )
            if callable(binder):
                cm = binder(request_id=request_id)
                if hasattr(cm, "__enter__"):
                    stack.enter_context(cm)
        yield request_id


def _extract_header(headers: list[tuple[bytes, bytes]], key: bytes) -> str | None:
    target = key.lower()
    for name, value in headers:
        if name.lower() == target:
            return value.decode("latin-1")
    return None


def _upsert_header(
    headers: list[tuple[bytes, bytes]],
    key: bytes,
    value: bytes,
) -> list[tuple[bytes, bytes]]:
    target = key.lower()
    filtered = [(k, v) for k, v in headers if k.lower() != target]
    filtered.append((key, value))
    return filtered


class RequestIdMiddleware:
    """ASGI middleware generating, binding, and returning X-Request-ID."""

    def __init__(self, app: ASGIApp, *, header_name: str = REQUEST_ID_HEADER) -> None:
        self.app = app
        self._header_bytes = header_name.lower().encode("latin-1")

    async def __call__(
        self,
        scope: MutableMapping[str, Any],
        receive: Callable[[], Awaitable[Any]],
        send: Callable[[Any], Awaitable[None]],
    ) -> None:
        """Bind request ID for HTTP/WebSocket scopes and echo header on responses."""
        if scope.get("type") not in {"http", "websocket"}:
            await self.app(scope, receive, send)
            return

        raw_headers = list(scope.get("headers") or [])
        request_id = sanitize_request_id(
            _extract_header(raw_headers, self._header_bytes)
        )
        scope["headers"] = _upsert_header(
            raw_headers,
            self._header_bytes,
            request_id.encode("latin-1"),
        )
        state = scope.setdefault("state", {})
        if isinstance(state, MutableMapping):
            state["request_id"] = request_id

        async def send_with_request_id(message: MutableMapping[str, Any]) -> None:
            if message.get("type") == "http.response.start":
                resp_headers = list(message.get("headers") or [])
                message["headers"] = _upsert_header(
                    resp_headers,
                    self._header_bytes,
                    request_id.encode("latin-1"),
                )
            await send(message)

        with _bind_request_context(request_id):
            await self.app(scope, receive, send_with_request_id)


__all__ = [
    "REQUEST_ID_HEADER",
    "RequestIdMiddleware",
    "get_current_request_id",
    "sanitize_request_id",
]
