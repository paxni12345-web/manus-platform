"""Unit tests for SlackClient HTTP mapping and pagination."""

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
from packages.connectors.http import ConnectorHttpClient
from packages.connectors.slack.client import DEFAULT_SLACK_BASE_URL, SlackClient


@pytest.mark.asyncio
async def test_slack_client_list_channels_pagination() -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_SLACK_BASE_URL}/conversations.list").mock(
            side_effect=[
                httpx.Response(
                    200,
                    json={
                        "ok": True,
                        "channels": [{"id": "C1", "name": "general"}],
                        "response_metadata": {"next_cursor": "c2"},
                    },
                ),
                httpx.Response(
                    200,
                    json={
                        "ok": True,
                        "channels": [{"id": "C2", "name": "random"}],
                        "response_metadata": {"next_cursor": ""},
                    },
                ),
            ]
        )
        client = SlackClient(access_token="xoxb-tok")
        channels = await client.list_channels(limit=10)
        await client.aclose()
    assert [c.id for c in channels] == ["C1", "C2"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "exc_cls"),
    [
        (401, TokenExpiredError),
        (403, ScopeInsufficientError),
        (429, RateLimitedError),
        (503, ProviderDownError),
    ],
)
async def test_slack_client_error_mapping(
    status: int, exc_cls: type[Exception]
) -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_SLACK_BASE_URL}/conversations.list").mock(
            return_value=httpx.Response(status, json={"ok": False})
        )
        http = ConnectorHttpClient(connector_id="slack", max_retries=0)
        client = SlackClient(access_token="xoxb-tok", http_client=http)
        with pytest.raises(exc_cls):
            await client.list_channels()
        await http.aclose()
