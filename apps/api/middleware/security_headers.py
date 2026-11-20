"""HTTP security headers ASGI middleware (CSP, HSTS, X-Content-Type-Options, DENY).

Callers: apps.api.main ASGI middleware stack, middleware unit tests.
Constraints: Pure ASGI (streaming-safe); sets frame-ancestors 'none' and nosniff.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

DEFAULT_CSP = (
    "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'self'"
)
DEFAULT_HSTS_VALUE = "max-age=31536000; includeSubDomains"
DEFAULT_REFERRER_POLICY = "strict-origin-when-cross-origin"

ASGIApp = Callable[
    [
        MutableMapping[str, Any],
        Callable[[], Awaitable[Any]],
        Callable[[Any], Awaitable[None]],
    ],
    Awaitable[None],
]


def build_security_headers(
    *,
    csp: str = DEFAULT_CSP,
    include_hsts: bool = True,
    hsts_value: str = DEFAULT_HSTS_VALUE,
    referrer_policy: str = DEFAULT_REFERRER_POLICY,
) -> list[tuple[bytes, bytes]]:
    """Build baseline HTTP security response header pairs."""
    headers: list[tuple[bytes, bytes]] = [
        (b"content-security-policy", csp.encode("latin-1")),
        (b"x-content-type-options", b"nosniff"),
        (b"x-frame-options", b"DENY"),
        (b"referrer-policy", referrer_policy.encode("latin-1")),
        (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
    ]
    if include_hsts:
        headers.append((b"strict-transport-security", hsts_value.encode("latin-1")))
    return headers


class SecurityHeadersMiddleware:
    """ASGI middleware injecting defensive security headers on all HTTP responses."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        csp: str = DEFAULT_CSP,
        include_hsts: bool = True,
        hsts_value: str = DEFAULT_HSTS_VALUE,
        referrer_policy: str = DEFAULT_REFERRER_POLICY,
    ) -> None:
        self.app = app
        self._header_pairs = build_security_headers(
            csp=csp,
            include_hsts=include_hsts,
            hsts_value=hsts_value,
            referrer_policy=referrer_policy,
        )

    async def __call__(
        self,
        scope: MutableMapping[str, Any],
        receive: Callable[[], Awaitable[Any]],
        send: Callable[[Any], Awaitable[None]],
    ) -> None:
        """Append configured security headers unless already set downstream."""
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_security_headers(message: MutableMapping[str, Any]) -> None:
            if message.get("type") == "http.response.start":
                headers = list(message.get("headers") or [])
                existing_names = {name.lower() for name, _value in headers}
                for key_bytes, val_bytes in self._header_pairs:
                    if key_bytes not in existing_names:
                        headers.append((key_bytes, val_bytes))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_security_headers)


__all__ = [
    "DEFAULT_CSP",
    "DEFAULT_HSTS_VALUE",
    "DEFAULT_REFERRER_POLICY",
    "SecurityHeadersMiddleware",
    "build_security_headers",
]
