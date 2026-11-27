"""Allowlist-based CORS ASGI middleware configured from Settings.cors_origins.

Callers: apps.api.main ASGI middleware stack, middleware unit tests.
Constraints: Rejects origins outside settings.cors_origins; no wildcard credentials.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, MutableMapping, Sequence
from typing import Any

from packages.config.settings import Settings, get_settings

DEFAULT_ALLOW_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS")
DEFAULT_ALLOW_HEADERS = (
    "Authorization",
    "Cache-Control",
    "Content-Type",
    "Accept",
    "Idempotency-Key",
    "Last-Event-ID",
    "X-Request-ID",
)
DEFAULT_EXPOSE_HEADERS = ("X-Request-ID", "Content-Disposition")

ASGIApp = Callable[
    [
        MutableMapping[str, Any],
        Callable[[], Awaitable[Any]],
        Callable[[Any], Awaitable[None]],
    ],
    Awaitable[None],
]


def normalize_origin(origin: str) -> str:
    """Normalize an HTTP origin string by stripping whitespace and trailing slashes."""
    return origin.strip().rstrip("/")


def is_origin_allowed(origin: str | None, allowed_origins: Sequence[str]) -> bool:
    """Return True strictly when origin exactly matches an entry in allowed_origins."""
    if not origin:
        return False
    normalized_origin = normalize_origin(origin)
    if not normalized_origin or normalized_origin == "*":
        return False
    normalized_allowlist = {
        normalize_origin(entry)
        for entry in allowed_origins
        if entry and normalize_origin(entry) != "*"
    }
    return normalized_origin in normalized_allowlist


def create_cors_config(settings: Settings | None = None) -> dict[str, Any]:
    """Build normalized CORS configuration dictionary from application settings."""
    cfg = settings or get_settings()
    return {
        "allow_origins": list(cfg.cors_origins),
        "allow_credentials": True,
        "allow_methods": list(DEFAULT_ALLOW_METHODS),
        "allow_headers": list(DEFAULT_ALLOW_HEADERS),
        "expose_headers": list(DEFAULT_EXPOSE_HEADERS),
        "max_age": 600,
    }


def _get_origin_header(scope: MutableMapping[str, Any]) -> str | None:
    for name, value in scope.get("headers") or ():
        if bytes(name).lower() == b"origin":
            if isinstance(value, (bytes, bytearray)):
                return bytes(value).decode("latin-1")
            return str(value)
    return None


class CorsMiddleware:
    """Pure ASGI CORS middleware enforcing exact origin allowlists from Settings."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        allow_origins: Sequence[str] | None = None,
        settings: Settings | None = None,
        allow_credentials: bool = True,
        allow_methods: Sequence[str] = DEFAULT_ALLOW_METHODS,
        allow_headers: Sequence[str] = DEFAULT_ALLOW_HEADERS,
        expose_headers: Sequence[str] = DEFAULT_EXPOSE_HEADERS,
        max_age: int = 600,
    ) -> None:
        resolved = settings or get_settings()
        origins = allow_origins if allow_origins is not None else resolved.cors_origins
        self.app = app
        self._allowed_origins = [normalize_origin(o) for o in origins if o.strip()]
        self._allow_credentials = allow_credentials
        self._allow_methods = ", ".join(allow_methods)
        self._allow_headers = ", ".join(allow_headers)
        self._expose_headers = ", ".join(expose_headers)
        self._max_age = str(max_age)

    async def __call__(
        self,
        scope: MutableMapping[str, Any],
        receive: Callable[[], Awaitable[Any]],
        send: Callable[[Any], Awaitable[None]],
    ) -> None:
        """Handle preflight requests and attach CORS headers for allowed origins."""
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        origin = _get_origin_header(scope)
        method = str(scope.get("method", "GET")).upper()
        allowed = is_origin_allowed(origin, self._allowed_origins)

        if method == "OPTIONS" and origin is not None:
            headers: list[tuple[bytes, bytes]] = [(b"vary", b"Origin")]
            if not allowed:
                await send(
                    {"type": "http.response.start", "status": 403, "headers": headers}
                )
                await send(
                    {"type": "http.response.body", "body": b"", "more_body": False}
                )
                return
            headers.extend(
                [
                    (b"access-control-allow-origin", origin.encode("latin-1")),
                    (
                        b"access-control-allow-methods",
                        self._allow_methods.encode("latin-1"),
                    ),
                    (
                        b"access-control-allow-headers",
                        self._allow_headers.encode("latin-1"),
                    ),
                    (b"access-control-max-age", self._max_age.encode("ascii")),
                ]
            )
            if self._allow_credentials:
                headers.append((b"access-control-allow-credentials", b"true"))
            await send(
                {"type": "http.response.start", "status": 204, "headers": headers}
            )
            await send({"type": "http.response.body", "body": b"", "more_body": False})
            return

        if origin is None:
            await self.app(scope, receive, send)
            return

        async def send_with_cors(message: MutableMapping[str, Any]) -> None:
            if message.get("type") == "http.response.start":
                resp_headers = list(message.get("headers") or [])
                resp_headers.append((b"vary", b"Origin"))
                if allowed and origin is not None:
                    resp_headers.append(
                        (b"access-control-allow-origin", origin.encode("latin-1"))
                    )
                    if self._allow_credentials:
                        resp_headers.append(
                            (b"access-control-allow-credentials", b"true")
                        )
                    if self._expose_headers:
                        resp_headers.append(
                            (
                                b"access-control-expose-headers",
                                self._expose_headers.encode("latin-1"),
                            )
                        )
                message["headers"] = resp_headers
            await send(message)

        await self.app(scope, receive, send_with_cors)


__all__ = [
    "CorsMiddleware",
    "DEFAULT_ALLOW_HEADERS",
    "DEFAULT_ALLOW_METHODS",
    "DEFAULT_EXPOSE_HEADERS",
    "create_cors_config",
    "is_origin_allowed",
    "normalize_origin",
]
