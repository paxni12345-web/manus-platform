"""Maintenance mode ASGI middleware returning 503 for write methods.

Callers: apps.api.app_factory and API middleware unit tests.
Constraints: Allows GET/HEAD/OPTIONS; rejects POST/PUT/PATCH/DELETE with 503.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any, Final

from packages.platform.maintenance_mode import MaintenanceMode

ASGIApp = Callable[
    [
        MutableMapping[str, Any],
        Callable[[], Awaitable[MutableMapping[str, Any]]],
        Callable[[MutableMapping[str, Any]], Awaitable[None]],
    ],
    Awaitable[None],
]

_READ_METHODS: Final[frozenset[str]] = frozenset({"GET", "HEAD", "OPTIONS"})


class MaintenanceMiddleware:
    """ASGI middleware blocking mutating HTTP requests during maintenance mode."""

    def __init__(self, app: ASGIApp, *, maintenance: MaintenanceMode) -> None:
        self._app = app
        self._maintenance = maintenance

    async def __call__(
        self,
        scope: MutableMapping[str, Any],
        receive: Callable[[], Awaitable[MutableMapping[str, Any]]],
        send: Callable[[MutableMapping[str, Any]], Awaitable[None]],
    ) -> None:
        if scope.get("type") != "http":
            await self._app(scope, receive, send)
            return

        method = str(scope.get("method", "GET")).upper()
        if method not in _READ_METHODS and await self._maintenance.is_enabled():
            state = await self._maintenance.get_state()
            body = json.dumps(
                {
                    "error": {
                        "code": "MAINTENANCE_MODE",
                        "message": state.message,
                    }
                }
            ).encode("utf-8")
            await send(
                {
                    "type": "http.response.start",
                    "status": 503,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"retry-after", b"60"),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        await self._app(scope, receive, send)


__all__ = ["MaintenanceMiddleware"]
