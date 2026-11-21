"""Single-flight OAuth2 token refresher per linked account.

Callers: ConnectorService and connector HTTP clients.
Constraints: Concurrent calls for the same account_id execute only one refresh.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from packages.connectors.errors import TokenExpiredError

RefreshFn = Callable[[str], Awaitable[dict[str, Any]]]
ExpireFn = Callable[[str], Awaitable[None]]


class TokenRefresher:
    """Coalesces concurrent OAuth token refresh calls per account_id."""

    def __init__(
        self,
        *,
        refresh_fn: RefreshFn,
        mark_expired_fn: ExpireFn | None = None,
    ) -> None:
        self._refresh_fn = refresh_fn
        self._mark_expired_fn = mark_expired_fn
        self._inflight: dict[str, asyncio.Task[dict[str, Any]]] = {}
        self._lock = asyncio.Lock()

    async def refresh(self, account_id: str, connector_id: str) -> dict[str, Any]:
        """Refresh token for account_id, coalescing concurrent callers."""
        async with self._lock:
            task = self._inflight.get(account_id)
            if task is None:
                task = asyncio.create_task(self._do_refresh(account_id, connector_id))
                self._inflight[account_id] = task
        try:
            return await task
        finally:
            async with self._lock:
                if self._inflight.get(account_id) is task and task.done():
                    self._inflight.pop(account_id, None)

    async def _do_refresh(self, account_id: str, connector_id: str) -> dict[str, Any]:
        try:
            return await self._refresh_fn(account_id)
        except Exception as exc:
            if self._mark_expired_fn is not None:
                await self._mark_expired_fn(account_id)
            raise TokenExpiredError(connector_id, account_id=account_id) from exc


__all__ = ["ExpireFn", "RefreshFn", "TokenRefresher"]
