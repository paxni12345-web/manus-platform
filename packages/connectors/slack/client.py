"""Typed async Slack Web API client built on ConnectorHttpClient.

Callers: SlackConnector tool handlers and healthcheck.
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
from packages.connectors.pagination import paginate_cursor
from packages.connectors.slack.auth import CONNECTOR_ID, build_auth_headers
from packages.connectors.slack.schemas import (
    SlackChannel,
    SlackMessage,
    SlackPostResult,
    normalize_channel,
    normalize_message,
)

DEFAULT_SLACK_BASE_URL: Final[str] = "https://slack.com/api"


class SlackClient:
    """Async HTTP client for Slack Web API."""

    def __init__(
        self,
        *,
        access_token: str,
        http_client: ConnectorHttpClient | None = None,
        base_url: str = DEFAULT_SLACK_BASE_URL,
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
        endpoint: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
    ) -> dict[str, Any]:
        url = f"{self._base_url}/{endpoint.lstrip('/')}"
        resp: httpx.Response = await self._http.request(
            method,
            url,
            headers=build_auth_headers(self._access_token),
            params=params,
            json_body=json_body,
        )
        self._raise_for_status(resp, endpoint)
        data = resp.json()
        payload = data if isinstance(data, dict) else {}
        if payload.get("ok") is False:
            err = str(payload.get("error", ""))
            if err in {"invalid_auth", "token_revoked", "token_expired"}:
                raise TokenExpiredError(CONNECTOR_ID)
            if err == "missing_scope":
                raise ScopeInsufficientError(CONNECTOR_ID, frozenset())
            if err == "ratelimited":
                raise RateLimitedError(CONNECTOR_ID)
        return payload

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

    async def list_channels(
        self, *, limit: int = 50, max_pages: int = 5
    ) -> list[SlackChannel]:
        """List Slack channels with bounded cursor pagination."""

        async def _fetch_page(
            cursor: str | None,
        ) -> tuple[list[SlackChannel], str | None]:
            params: dict[str, Any] = {"limit": min(limit, 200)}
            if cursor:
                params["cursor"] = cursor
            payload = await self._request_json(
                "GET", "conversations.list", params=params
            )
            raw_items = payload.get("channels")
            items = (
                [normalize_channel(c) for c in raw_items if isinstance(c, dict)]
                if isinstance(raw_items, list)
                else []
            )
            meta = payload.get("response_metadata")
            next_cursor = (
                str(meta.get("next_cursor", "")) if isinstance(meta, dict) else ""
            )
            return items, next_cursor or None

        results: list[SlackChannel] = []
        async for ch in paginate_cursor(
            _fetch_page, max_pages=max_pages, max_items=limit
        ):
            results.append(ch)
        return results

    async def read_channel(
        self, channel_id: str, *, limit: int = 50, max_pages: int = 3
    ) -> list[SlackMessage]:
        """Read recent messages from a Slack channel."""

        async def _fetch_page(
            cursor: str | None,
        ) -> tuple[list[SlackMessage], str | None]:
            params: dict[str, Any] = {
                "channel": channel_id,
                "limit": min(limit, 200),
            }
            if cursor:
                params["cursor"] = cursor
            payload = await self._request_json(
                "GET", "conversations.history", params=params
            )
            raw_msgs = payload.get("messages")
            items = (
                [
                    normalize_message(m, default_channel=channel_id)
                    for m in raw_msgs
                    if isinstance(m, dict)
                ]
                if isinstance(raw_msgs, list)
                else []
            )
            meta = payload.get("response_metadata")
            next_cursor = (
                str(meta.get("next_cursor", "")) if isinstance(meta, dict) else ""
            )
            return items, next_cursor or None

        results: list[SlackMessage] = []
        async for msg in paginate_cursor(
            _fetch_page, max_pages=max_pages, max_items=limit
        ):
            results.append(msg)
        return results

    async def search_messages(
        self, query: str, *, count: int = 20
    ) -> list[SlackMessage]:
        """Search Slack messages matching query."""
        payload = await self._request_json(
            "GET", "search.messages", params={"query": query, "count": min(count, 100)}
        )
        msgs = payload.get("messages")
        matches = msgs.get("matches") if isinstance(msgs, dict) else []
        if not isinstance(matches, list):
            return []
        return [normalize_message(m) for m in matches if isinstance(m, dict)]

    async def post_message(
        self, *, channel: str, text: str, thread_ts: str | None = None
    ) -> SlackPostResult:
        """Post a message to a Slack channel or thread."""
        body: dict[str, Any] = {"channel": channel, "text": text}
        if thread_ts:
            body["thread_ts"] = thread_ts
        payload = await self._request_json("POST", "chat.postMessage", json_body=body)
        return SlackPostResult(
            ok=bool(payload.get("ok", True)),
            channel=str(payload.get("channel", channel)),
            ts=str(payload.get("ts", "")),
        )

    async def auth_test(self) -> dict[str, Any]:
        """Verify Slack bot/user token via auth.test."""
        return await self._request_json("POST", "auth.test")


__all__ = ["DEFAULT_SLACK_BASE_URL", "SlackClient"]
