"""Typed async Google Calendar REST API client built on ConnectorHttpClient.

Callers: GoogleCalendarConnector tool handlers and healthcheck.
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
from packages.connectors.google_calendar.auth import CONNECTOR_ID, build_auth_headers
from packages.connectors.google_calendar.schemas import (
    BusyInterval,
    CalendarEvent,
    normalize_busy_intervals,
    normalize_event,
)
from packages.connectors.http import ConnectorHttpClient
from packages.connectors.pagination import paginate_cursor

DEFAULT_GCAL_BASE_URL: Final[str] = "https://www.googleapis.com/calendar/v3"


class GoogleCalendarClient:
    """Async HTTP client for Google Calendar v3 API."""

    def __init__(
        self,
        *,
        access_token: str,
        http_client: ConnectorHttpClient | None = None,
        base_url: str = DEFAULT_GCAL_BASE_URL,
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
        if resp.status_code == 204 or not resp.content:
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

    async def list_events(
        self,
        *,
        calendar_id: str = "primary",
        time_min: str | None = None,
        time_max: str | None = None,
        max_results: int = 50,
        max_pages: int = 5,
    ) -> list[CalendarEvent]:
        """List calendar events with bounded cursor pagination."""

        async def _fetch_page(
            cursor: str | None,
        ) -> tuple[list[CalendarEvent], str | None]:
            params: dict[str, Any] = {
                "maxResults": min(max_results, 250),
                "singleEvents": "true",
            }
            if time_min:
                params["timeMin"] = time_min
            if time_max:
                params["timeMax"] = time_max
            if cursor:
                params["pageToken"] = cursor
            payload = await self._request_json(
                "GET", f"calendars/{calendar_id}/events", params=params
            )
            raw_items = payload.get("items")
            items = (
                [normalize_event(ev) for ev in raw_items if isinstance(ev, dict)]
                if isinstance(raw_items, list)
                else []
            )
            next_token = payload.get("nextPageToken")
            return items, str(next_token) if next_token else None

        results: list[CalendarEvent] = []
        async for ev in paginate_cursor(
            _fetch_page, max_pages=max_pages, max_items=max_results
        ):
            results.append(ev)
        return results

    async def find_free_time(
        self,
        *,
        time_min: str,
        time_max: str,
        calendar_id: str = "primary",
    ) -> list[BusyInterval]:
        """Query busy intervals for a calendar within [time_min, time_max]."""
        payload = await self._request_json(
            "POST",
            "freeBusy",
            json_body={
                "timeMin": time_min,
                "timeMax": time_max,
                "items": [{"id": calendar_id}],
            },
        )
        return normalize_busy_intervals(payload, calendar_id=calendar_id)

    async def create_event(
        self,
        *,
        summary: str,
        start: str,
        end: str,
        description: str = "",
        calendar_id: str = "primary",
    ) -> CalendarEvent:
        """Create a Google Calendar event."""
        body: dict[str, Any] = {
            "summary": summary,
            "description": description,
            "start": {"dateTime": start},
            "end": {"dateTime": end},
        }
        payload = await self._request_json(
            "POST", f"calendars/{calendar_id}/events", json_body=body
        )
        return normalize_event(payload)

    async def update_event(
        self,
        *,
        event_id: str,
        calendar_id: str = "primary",
        summary: str | None = None,
        start: str | None = None,
        end: str | None = None,
        description: str | None = None,
    ) -> CalendarEvent:
        """Patch an existing Google Calendar event."""
        body: dict[str, Any] = {}
        if summary is not None:
            body["summary"] = summary
        if description is not None:
            body["description"] = description
        if start is not None:
            body["start"] = {"dateTime": start}
        if end is not None:
            body["end"] = {"dateTime": end}
        payload = await self._request_json(
            "PATCH", f"calendars/{calendar_id}/events/{event_id}", json_body=body
        )
        return normalize_event(payload)

    async def delete_event(
        self, *, event_id: str, calendar_id: str = "primary"
    ) -> dict[str, Any]:
        """Delete a Google Calendar event."""
        await self._request_json("DELETE", f"calendars/{calendar_id}/events/{event_id}")
        return {"deleted": True, "event_id": event_id}

    async def get_calendar(self, calendar_id: str = "primary") -> dict[str, Any]:
        """Fetch calendar metadata for healthcheck."""
        return await self._request_json("GET", f"calendars/{calendar_id}")


__all__ = ["DEFAULT_GCAL_BASE_URL", "GoogleCalendarClient"]
