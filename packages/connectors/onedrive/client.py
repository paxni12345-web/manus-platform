"""Async HTTP client for Microsoft OneDrive built on `ConnectorHttpClient`."""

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
from packages.connectors.onedrive.auth import CONNECTOR_ID, build_auth_headers
from packages.connectors.onedrive.schemas import OnedriveItem, normalize_onedrive_item
from packages.connectors.pagination import paginate_cursor

DEFAULT_ONEDRIVE_BASE_URL: Final[str] = "https://graph.microsoft.com/v1.0/me/drive"


class OnedriveClient:
    """Typed async client for Microsoft OneDrive REST API."""

    def __init__(
        self,
        *,
        access_token: str,
        http_client: ConnectorHttpClient | None = None,
        base_url: str = DEFAULT_ONEDRIVE_BASE_URL,
    ) -> None:
        self._access_token = access_token
        self._owns_http = http_client is None
        self._http = http_client or ConnectorHttpClient(connector_id=CONNECTOR_ID)
        self._base_url = base_url.rstrip("/")

    async def aclose(self) -> None:
        """Close owned ConnectorHttpClient."""
        if self._owns_http:
            await self._http.aclose()

    def _raise_for_status(self, resp: httpx.Response, resource: str) -> None:
        if resp.status_code == 401:
            raise TokenExpiredError(CONNECTOR_ID)
        if resp.status_code == 403:
            raise ScopeInsufficientError(CONNECTOR_ID, frozenset())
        if resp.status_code == 404:
            raise NotFoundError(CONNECTOR_ID, resource)
        if resp.status_code == 429:
            retry_after = resp.headers.get("Retry-After")
            wait_s = (
                float(retry_after) if retry_after and retry_after.isdigit() else None
            )
            raise RateLimitedError(CONNECTOR_ID, retry_after_s=wait_s)
        if resp.status_code >= 400:
            raise ProviderDownError(CONNECTOR_ID, status_code=resp.status_code)

    async def request_json(
        self,
        method: str,
        endpoint: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
    ) -> dict[str, Any]:
        """Execute an authenticated HTTP request and map errors."""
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
        return (
            data
            if isinstance(data, dict)
            else {"items": data if isinstance(data, list) else []}
        )

    async def list_items(
        self,
        method: str,
        endpoint: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        limit: int = 50,
        max_pages: int = 3,
    ) -> list[OnedriveItem]:
        """Fetch bounded paginated list items from `endpoint`."""

        async def _fetch(cursor: str | None) -> tuple[list[OnedriveItem], str | None]:
            req_params = dict(params or {})
            if cursor:
                req_params["cursor"] = cursor
            payload = await self.request_json(
                method, endpoint, params=req_params or None, json_body=json_body
            )
            raw = (
                payload.get("items")
                or payload.get("values")
                or payload.get("records")
                or payload.get("bases")
                or payload.get("issues")
                or payload.get("entries")
                or []
            )
            items = (
                [normalize_onedrive_item(r) for r in raw if isinstance(r, dict)]
                if isinstance(raw, list)
                else []
            )
            nxt = payload.get("next_cursor") or payload.get("nextPageToken")
            return items, str(nxt) if nxt else None

        out: list[OnedriveItem] = []
        async for item in paginate_cursor(_fetch, max_pages=max_pages, max_items=limit):
            out.append(item)
        return out

    async def healthcheck(self) -> dict[str, Any]:
        """Check upstream Microsoft OneDrive API connectivity."""
        return await self.request_json("GET", "root/children")


__all__ = ["DEFAULT_ONEDRIVE_BASE_URL", "OnedriveClient"]
