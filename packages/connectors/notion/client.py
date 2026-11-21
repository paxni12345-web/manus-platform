"""Typed async Notion REST API client built on ConnectorHttpClient.

Callers: NotionConnector tool handlers and healthcheck.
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
from packages.connectors.notion.auth import CONNECTOR_ID, build_auth_headers
from packages.connectors.notion.schemas import NotionPage, normalize_notion_page
from packages.connectors.pagination import paginate_cursor

DEFAULT_NOTION_BASE_URL: Final[str] = "https://api.notion.com/v1"


class NotionClient:
    """Async HTTP client for Notion REST API v1."""

    def __init__(
        self,
        *,
        access_token: str,
        http_client: ConnectorHttpClient | None = None,
        base_url: str = DEFAULT_NOTION_BASE_URL,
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

    async def search(
        self, query: str, *, page_size: int = 20, max_pages: int = 5
    ) -> list[NotionPage]:
        """Search Notion pages and databases with bounded cursor pagination."""

        async def _fetch_page(
            cursor: str | None,
        ) -> tuple[list[NotionPage], str | None]:
            body: dict[str, Any] = {"query": query, "page_size": min(page_size, 100)}
            if cursor:
                body["start_cursor"] = cursor
            payload = await self._request_json("POST", "search", json_body=body)
            raw_items = payload.get("results")
            items = (
                [normalize_notion_page(r) for r in raw_items if isinstance(r, dict)]
                if isinstance(raw_items, list)
                else []
            )
            next_cursor = (
                payload.get("next_cursor") if payload.get("has_more") else None
            )
            return items, str(next_cursor) if next_cursor else None

        results: list[NotionPage] = []
        async for page in paginate_cursor(
            _fetch_page, max_pages=max_pages, max_items=page_size
        ):
            results.append(page)
        return results

    async def read_page(self, page_id: str) -> NotionPage:
        """Fetch a Notion page by ID."""
        payload = await self._request_json("GET", f"pages/{page_id}")
        return normalize_notion_page(payload)

    async def query_database(
        self,
        database_id: str,
        *,
        filter_obj: dict[str, Any] | None = None,
        page_size: int = 50,
    ) -> list[NotionPage]:
        """Query a Notion database."""
        body: dict[str, Any] = {"page_size": min(page_size, 100)}
        if filter_obj:
            body["filter"] = filter_obj
        payload = await self._request_json(
            "POST", f"databases/{database_id}/query", json_body=body
        )
        raw_items = payload.get("results")
        if not isinstance(raw_items, list):
            return []
        return [normalize_notion_page(r) for r in raw_items if isinstance(r, dict)]

    async def create_page(
        self,
        *,
        parent_id: str,
        title: str,
        parent_type: str = "page_id",
        properties: dict[str, Any] | None = None,
    ) -> NotionPage:
        """Create a Notion page under a parent page or database."""
        props = dict(properties or {})
        if "title" not in props and parent_type == "page_id":
            props["title"] = {"title": [{"text": {"content": title}}]}
        payload = await self._request_json(
            "POST",
            "pages",
            json_body={"parent": {parent_type: parent_id}, "properties": props},
        )
        return normalize_notion_page(payload)

    async def update_page(
        self,
        *,
        page_id: str,
        properties: dict[str, Any] | None = None,
        archived: bool | None = None,
    ) -> NotionPage:
        """Update properties or archive state of a Notion page."""
        body: dict[str, Any] = {}
        if properties is not None:
            body["properties"] = properties
        if archived is not None:
            body["archived"] = archived
        payload = await self._request_json("PATCH", f"pages/{page_id}", json_body=body)
        return normalize_notion_page(payload)

    async def get_bot_user(self) -> dict[str, Any]:
        """Fetch current bot user for healthcheck."""
        return await self._request_json("GET", "users/me")


__all__ = ["DEFAULT_NOTION_BASE_URL", "NotionClient"]
