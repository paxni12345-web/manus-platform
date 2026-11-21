"""Unit tests for GoogleCalendarClient HTTP mapping and pagination."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.connectors.errors import (
    ProviderDownError,
    RateLimitedError,
    ScopeInsufficientError,
    TokenExpiredError,
)
from packages.connectors.google_calendar.client import (
    DEFAULT_GCAL_BASE_URL,
    GoogleCalendarClient,
)
from packages.connectors.http import ConnectorHttpClient


@pytest.mark.asyncio
async def test_gcal_client_list_events_pagination() -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_GCAL_BASE_URL}/calendars/primary/events").mock(
            side_effect=[
                httpx.Response(
                    200,
                    json={
                        "items": [{"id": "e1", "summary": "Standup"}],
                        "nextPageToken": "p2",
                    },
                ),
                httpx.Response(
                    200,
                    json={"items": [{"id": "e2", "summary": "Retro"}]},
                ),
            ]
        )
        client = GoogleCalendarClient(access_token="tok")
        events = await client.list_events(max_results=10)
        await client.aclose()
    assert [e.id for e in events] == ["e1", "e2"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "exc_cls"),
    [
        (401, TokenExpiredError),
        (403, ScopeInsufficientError),
        (429, RateLimitedError),
        (502, ProviderDownError),
    ],
)
async def test_gcal_client_error_mapping(status: int, exc_cls: type[Exception]) -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_GCAL_BASE_URL}/calendars/primary").mock(
            return_value=httpx.Response(status, json={"error": "err"})
        )
        http = ConnectorHttpClient(connector_id="google_calendar", max_retries=0)
        client = GoogleCalendarClient(access_token="tok", http_client=http)
        with pytest.raises(exc_cls):
            await client.get_calendar()
        await http.aclose()
