"""Unit tests for GitHubClient HTTP mapping and pagination."""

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
from packages.connectors.github.client import DEFAULT_GITHUB_BASE_URL, GitHubClient
from packages.connectors.http import ConnectorHttpClient


@pytest.mark.asyncio
async def test_github_client_list_issues_pagination() -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_GITHUB_BASE_URL}/repos/org/app/issues").mock(
            side_effect=[
                httpx.Response(200, json=[{"number": 1, "title": "Bug"}]),
                httpx.Response(200, json=[]),
            ]
        )
        client = GitHubClient(access_token="ghp_tok")
        issues = await client.list_issues("org/app", per_page=1, max_pages=3)
        await client.aclose()
    assert [i.number for i in issues] == [1]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "exc_cls"),
    [
        (401, TokenExpiredError),
        (403, ScopeInsufficientError),
        (429, RateLimitedError),
        (500, ProviderDownError),
    ],
)
async def test_github_client_error_mapping(
    status: int, exc_cls: type[Exception]
) -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_GITHUB_BASE_URL}/user").mock(
            return_value=httpx.Response(status, json={"message": "err"})
        )
        http = ConnectorHttpClient(connector_id="github", max_retries=0)
        client = GitHubClient(access_token="ghp_tok", http_client=http)
        with pytest.raises(exc_cls):
            await client.get_user()
        await http.aclose()
