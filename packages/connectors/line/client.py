"""Typed async LINE Messaging API client built on ConnectorHttpClient.

Callers: LineConnector tool handlers and healthcheck.
Constraints: Maps 401/403/404/429/5xx to ConnectorError subclasses; bounded pagination.
"""

from __future__ import annotations

from typing import Any, Final

import httpx

from packages.connectors.errors import (
    NotFoundError,
    ProviderDownError,
    RateLimitedError,
    ScopeInsufficientError,
    TokenExpiredError,
)
from packages.connectors.http import ConnectorHttpClient
from packages.connectors.line.auth import CONNECTOR_ID, build_auth_headers
from packages.connectors.line.schemas import (
    LineSendResult,
    LineUserProfile,
    normalize_profile,
)
from packages.connectors.pagination import paginate_cursor

DEFAULT_LINE_BASE_URL: Final[str] = "https://api.line.me/v2/bot"


class LineClient:
    """Async HTTP client for LINE Messaging API v2."""

    def __init__(
        self,
        *,
        access_token: str,
        http_client: ConnectorHttpClient | None = None,
        base_url: str = DEFAULT_LINE_BASE_URL,
    ) -> None:
        self._access_token = access_token
        self._owns_http = http_client is None
        self._http = http_client or ConnectorHttpClient(connector_id=CONNECTOR_ID)
        self._base_url = base_url.rstrip("/")

    async def aclose(self) -> None:
        """Close owned HTTP client."""
        if self._owns_http:
            await self._http.aclose()

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
    ) -> dict[str, Any]:
        url = f"{self._base_url}/{path.lstrip('/')}"
        resp: httpx.Response = await self._http.request(
            method,
            url,
            headers=build_auth_headers(self._access_token),
            params=params,
            json_body=json_body,
        )
        self._raise_for_status(resp, path)
        if not resp.content:
            return {}
        data = resp.json()
        return data if isinstance(data, dict) else {}

    def _raise_for_status(self, resp: httpx.Response, resource: str) -> None:
        if resp.status_code == 401:
            raise TokenExpiredError(CONNECTOR_ID)
        if resp.status_code == 403:
            raise ScopeInsufficientError(CONNECTOR_ID, frozenset())
        if resp.status_code == 404:
            raise NotFoundError(CONNECTOR_ID, resource)
        if resp.status_code == 429:
            raise RateLimitedError(CONNECTOR_ID)
        if resp.status_code >= 400:
            raise ProviderDownError(CONNECTOR_ID, status_code=resp.status_code)

    async def get_profile(self, user_id: str) -> LineUserProfile:
        """Fetch a LINE user's profile."""
        payload = await self._request_json("GET", f"profile/{user_id}")
        return normalize_profile(payload)

    async def list_follower_ids(
        self, *, limit: int = 100, max_pages: int = 5
    ) -> list[str]:
        """List follower user IDs with bounded cursor pagination."""

        async def _fetch_page(
            cursor: str | None,
        ) -> tuple[list[str], str | None]:
            params: dict[str, Any] = {"limit": min(limit, 300)}
            if cursor:
                params["start"] = cursor
            payload = await self._request_json("GET", "followers/ids", params=params)
            raw_ids = payload.get("userIds")
            items = [str(uid) for uid in raw_ids] if isinstance(raw_ids, list) else []
            next_token = payload.get("next")
            return items, str(next_token) if next_token else None

        results: list[str] = []
        async for uid in paginate_cursor(
            _fetch_page, max_pages=max_pages, max_items=limit
        ):
            results.append(uid)
        return results

    async def set_rich_menu(self, *, user_id: str, rich_menu_id: str) -> LineSendResult:
        """Link a rich menu to a LINE user."""
        await self._request_json("POST", f"user/{user_id}/richmenu/{rich_menu_id}")
        return LineSendResult(ok=True)

    async def push_message(self, *, to: str, text: str) -> LineSendResult:
        """Send a push message to a LINE user, group, or room."""
        payload = await self._request_json(
            "POST",
            "message/push",
            json_body={"to": to, "messages": [{"type": "text", "text": text}]},
        )
        sent = payload.get("sentMessages")
        return LineSendResult(
            ok=True,
            sent_messages=sent if isinstance(sent, list) else [],
        )

    async def reply_message(self, *, reply_token: str, text: str) -> LineSendResult:
        """Reply to a LINE webhook event using replyToken."""
        payload = await self._request_json(
            "POST",
            "message/reply",
            json_body={
                "replyToken": reply_token,
                "messages": [{"type": "text", "text": text}],
            },
        )
        sent = payload.get("sentMessages")
        return LineSendResult(
            ok=True,
            sent_messages=sent if isinstance(sent, list) else [],
        )

    async def get_bot_info(self) -> dict[str, Any]:
        """Fetch bot info for healthcheck."""
        return await self._request_json("GET", "info")


__all__ = ["DEFAULT_LINE_BASE_URL", "LineClient"]
