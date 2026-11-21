"""Typed async Gmail REST API client built on ConnectorHttpClient.

Callers: GmailConnector tool handlers and healthcheck.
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
from packages.connectors.gmail.auth import CONNECTOR_ID, build_auth_headers
from packages.connectors.gmail.schemas import (
    GmailAttachment,
    GmailDraftResult,
    GmailMessage,
    GmailMessageSummary,
    GmailSendResult,
    build_rfc2822_raw,
    normalize_message,
    normalize_message_summary,
)
from packages.connectors.http import ConnectorHttpClient
from packages.connectors.pagination import paginate_cursor

DEFAULT_GMAIL_BASE_URL: Final[str] = "https://gmail.googleapis.com/gmail/v1/users/me"


class GmailClient:
    """Async HTTP client for Gmail v1 API."""

    def __init__(
        self,
        *,
        access_token: str,
        http_client: ConnectorHttpClient | None = None,
        base_url: str = DEFAULT_GMAIL_BASE_URL,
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
        if resp.status_code >= 500:
            raise ProviderDownError(CONNECTOR_ID, status_code=resp.status_code)
        if resp.status_code >= 400:
            raise ProviderDownError(CONNECTOR_ID, status_code=resp.status_code)

    async def search_messages(
        self,
        query: str,
        *,
        max_results: int = 20,
        max_pages: int = 5,
    ) -> list[GmailMessageSummary]:
        """Search Gmail messages with bounded cursor pagination."""

        async def _fetch_page(
            cursor: str | None,
        ) -> tuple[list[GmailMessageSummary], str | None]:
            params: dict[str, Any] = {
                "q": query,
                "maxResults": min(max_results, 100),
            }
            if cursor:
                params["pageToken"] = cursor
            payload = await self._request_json("GET", "messages", params=params)
            raw_items = payload.get("messages")
            items = (
                [normalize_message_summary(m) for m in raw_items if isinstance(m, dict)]
                if isinstance(raw_items, list)
                else []
            )
            next_token = payload.get("nextPageToken")
            return items, str(next_token) if next_token else None

        results: list[GmailMessageSummary] = []
        async for item in paginate_cursor(
            _fetch_page, max_pages=max_pages, max_items=max_results
        ):
            results.append(item)
        return results

    async def get_message(self, message_id: str) -> GmailMessage:
        """Fetch and normalize a single Gmail message."""
        payload = await self._request_json(
            "GET", f"messages/{message_id}", params={"format": "full"}
        )
        return normalize_message(payload)

    async def download_attachment(
        self, message_id: str, attachment_id: str
    ) -> GmailAttachment:
        """Download a Gmail message attachment."""
        payload = await self._request_json(
            "GET", f"messages/{message_id}/attachments/{attachment_id}"
        )
        return GmailAttachment(
            attachment_id=attachment_id,
            message_id=message_id,
            size=int(payload.get("size", 0)),
            data_b64=str(payload.get("data", "")),
        )

    async def create_draft(
        self, *, to: str, subject: str, body: str
    ) -> GmailDraftResult:
        """Create a Gmail draft message."""
        raw = build_rfc2822_raw(to=to, subject=subject, body=body)
        payload = await self._request_json(
            "POST", "drafts", json_body={"message": {"raw": raw}}
        )
        msg = payload.get("message")
        msg_id = str(msg.get("id", "")) if isinstance(msg, dict) else ""
        return GmailDraftResult(id=str(payload.get("id", "")), message_id=msg_id)

    async def modify_labels(
        self,
        message_id: str,
        *,
        add_labels: list[str] | None = None,
        remove_labels: list[str] | None = None,
    ) -> GmailMessage:
        """Add or remove labels on a Gmail message."""
        payload = await self._request_json(
            "POST",
            f"messages/{message_id}/modify",
            json_body={
                "addLabelIds": add_labels or [],
                "removeLabelIds": remove_labels or [],
            },
        )
        return normalize_message(payload)

    async def send_message(
        self, *, to: str, subject: str, body: str
    ) -> GmailSendResult:
        """Send an email via Gmail API."""
        raw = build_rfc2822_raw(to=to, subject=subject, body=body)
        payload = await self._request_json(
            "POST", "messages/send", json_body={"raw": raw}
        )
        labels_raw = payload.get("labelIds")
        labels = (
            [str(lbl) for lbl in labels_raw] if isinstance(labels_raw, list) else []
        )
        return GmailSendResult(
            id=str(payload.get("id", "")),
            thread_id=str(payload.get("threadId", "")),
            label_ids=labels,
        )

    async def get_profile(self) -> dict[str, Any]:
        """Fetch user profile for healthcheck."""
        return await self._request_json("GET", "profile")


__all__ = ["DEFAULT_GMAIL_BASE_URL", "GmailClient"]
