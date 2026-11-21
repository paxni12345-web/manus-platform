"""Typed async Google Drive REST API client built on ConnectorHttpClient.

Callers: GoogleDriveConnector tool handlers and healthcheck.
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
from packages.connectors.google_drive.auth import CONNECTOR_ID, build_auth_headers
from packages.connectors.google_drive.schemas import (
    DriveFile,
    DriveFileContent,
    DrivePermissionResult,
    normalize_drive_file,
)
from packages.connectors.http import ConnectorHttpClient
from packages.connectors.pagination import paginate_cursor

DEFAULT_GDRIVE_BASE_URL: Final[str] = "https://www.googleapis.com/drive/v3"


class GoogleDriveClient:
    """Async HTTP client for Google Drive v3 API."""

    def __init__(
        self,
        *,
        access_token: str,
        http_client: ConnectorHttpClient | None = None,
        base_url: str = DEFAULT_GDRIVE_BASE_URL,
    ) -> None:
        self._access_token = access_token
        self._owns_http = http_client is None
        self._http = http_client or ConnectorHttpClient(connector_id=CONNECTOR_ID)
        self._base_url = base_url.rstrip("/")

    async def aclose(self) -> None:
        """Close owned HTTP client."""
        if self._owns_http:
            await self._http.aclose()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        data: Any = None,
    ) -> httpx.Response:
        url = f"{self._base_url}/{path.lstrip('/')}"
        resp = await self._http.request(
            method,
            url,
            headers=build_auth_headers(self._access_token),
            params=params,
            json_body=json_body,
            data=data,
        )
        self._raise_for_status(resp, path)
        return resp

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
    ) -> dict[str, Any]:
        resp = await self._request(method, path, params=params, json_body=json_body)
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

    async def search_files(
        self,
        query: str,
        *,
        page_size: int = 20,
        max_pages: int = 5,
    ) -> list[DriveFile]:
        """Search Google Drive files with bounded cursor pagination."""

        async def _fetch_page(
            cursor: str | None,
        ) -> tuple[list[DriveFile], str | None]:
            params: dict[str, Any] = {
                "q": query,
                "pageSize": min(page_size, 100),
                "fields": (
                    "nextPageToken,files(id,name,mimeType,size,parents,webViewLink)"
                ),
            }
            if cursor:
                params["pageToken"] = cursor
            payload = await self._request_json("GET", "files", params=params)
            raw_files = payload.get("files")
            items = (
                [normalize_drive_file(f) for f in raw_files if isinstance(f, dict)]
                if isinstance(raw_files, list)
                else []
            )
            next_token = payload.get("nextPageToken")
            return items, str(next_token) if next_token else None

        results: list[DriveFile] = []
        async for f in paginate_cursor(
            _fetch_page, max_pages=max_pages, max_items=page_size
        ):
            results.append(f)
        return results

    async def read_file(self, file_id: str) -> DriveFileContent:
        """Download text content of a Google Drive file."""
        resp = await self._request("GET", f"files/{file_id}", params={"alt": "media"})
        return DriveFileContent(id=file_id, content=resp.text)

    async def upload_file(
        self,
        *,
        name: str,
        mime_type: str = "text/plain",
        parent_id: str | None = None,
    ) -> DriveFile:
        """Create a Google Drive file metadata entry."""
        body: dict[str, Any] = {"name": name, "mimeType": mime_type}
        if parent_id:
            body["parents"] = [parent_id]
        payload = await self._request_json("POST", "files", json_body=body)
        return normalize_drive_file(payload)

    async def move_file(
        self,
        *,
        file_id: str,
        add_parents: str,
        remove_parents: str = "",
    ) -> DriveFile:
        """Move a Google Drive file between folders."""
        params: dict[str, Any] = {"addParents": add_parents}
        if remove_parents:
            params["removeParents"] = remove_parents
        payload = await self._request_json("PATCH", f"files/{file_id}", params=params)
        return normalize_drive_file(payload)

    async def share_file(
        self,
        *,
        file_id: str,
        email: str,
        role: str = "reader",
        perm_type: str = "user",
    ) -> DrivePermissionResult:
        """Share a Google Drive file with a user or domain."""
        payload = await self._request_json(
            "POST",
            f"files/{file_id}/permissions",
            json_body={"role": role, "type": perm_type, "emailAddress": email},
        )
        return DrivePermissionResult(
            id=str(payload.get("id", "")),
            role=str(payload.get("role", role)),
            type=str(payload.get("type", perm_type)),
            email_address=str(payload.get("emailAddress", email)),
        )

    async def about(self) -> dict[str, Any]:
        """Fetch Drive about info for healthcheck."""
        return await self._request_json("GET", "about", params={"fields": "user"})


__all__ = ["DEFAULT_GDRIVE_BASE_URL", "GoogleDriveClient"]
