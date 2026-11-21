"""Typed async GitHub REST API client built on ConnectorHttpClient.

Callers: GitHubConnector tool handlers and healthcheck.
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
from packages.connectors.github.auth import CONNECTOR_ID, build_auth_headers
from packages.connectors.github.schemas import (
    GitHubCodeMatch,
    GitHubComment,
    GitHubFileContent,
    GitHubIssue,
    normalize_code_match,
    normalize_file_content,
    normalize_issue,
)
from packages.connectors.http import ConnectorHttpClient
from packages.connectors.pagination import paginate_offset

DEFAULT_GITHUB_BASE_URL: Final[str] = "https://api.github.com"


class GitHubClient:
    """Async HTTP client for GitHub REST API v3."""

    def __init__(
        self,
        *,
        access_token: str,
        http_client: ConnectorHttpClient | None = None,
        base_url: str = DEFAULT_GITHUB_BASE_URL,
    ) -> None:
        self._access_token = access_token
        self._owns_http = http_client is None
        self._http = http_client or ConnectorHttpClient(connector_id=CONNECTOR_ID)
        self._base_url = base_url.rstrip("/")

    async def aclose(self) -> None:
        """Close owned HTTP client."""
        if self._owns_http:
            await self._http.aclose()

    async def _request_any(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
    ) -> Any:
        url = f"{self._base_url}/{path.lstrip('/')}"
        resp: httpx.Response = await self._http.request(
            method,
            url,
            headers=build_auth_headers(self._access_token),
            params=params,
            json_body=json_body,
        )
        self._raise_for_status(resp, path)
        return resp.json()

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

    async def search_code(
        self, query: str, *, per_page: int = 20
    ) -> list[GitHubCodeMatch]:
        """Search code across GitHub repositories."""
        data = await self._request_any(
            "GET",
            "search/code",
            params={"q": query, "per_page": min(per_page, 100)},
        )
        items = data.get("items") if isinstance(data, dict) else []
        if not isinstance(items, list):
            return []
        return [normalize_code_match(it) for it in items if isinstance(it, dict)]

    async def read_file(
        self, repo: str, path: str, *, ref: str | None = None
    ) -> GitHubFileContent:
        """Read a file from a GitHub repository."""
        params = {"ref": ref} if ref else None
        data = await self._request_any(
            "GET", f"repos/{repo}/contents/{path.lstrip('/')}", params=params
        )
        return normalize_file_content(data if isinstance(data, dict) else {})

    async def list_issues(
        self,
        repo: str,
        *,
        state: str = "open",
        per_page: int = 30,
        max_pages: int = 3,
    ) -> list[GitHubIssue]:
        """List issues in a GitHub repository with bounded offset pagination."""

        async def _fetch_page(offset: int, size: int) -> list[GitHubIssue]:
            page = (offset // size) + 1
            data = await self._request_any(
                "GET",
                f"repos/{repo}/issues",
                params={"state": state, "per_page": size, "page": page},
            )
            if not isinstance(data, list):
                return []
            return [normalize_issue(it) for it in data if isinstance(it, dict)]

        results: list[GitHubIssue] = []
        async for issue in paginate_offset(
            _fetch_page,
            page_size=min(per_page, 100),
            max_pages=max_pages,
            max_items=per_page * max_pages,
        ):
            results.append(issue)
        return results

    async def list_prs(
        self, repo: str, *, state: str = "open", per_page: int = 30
    ) -> list[GitHubIssue]:
        """List pull requests in a GitHub repository."""
        data = await self._request_any(
            "GET",
            f"repos/{repo}/pulls",
            params={"state": state, "per_page": min(per_page, 100)},
        )
        if not isinstance(data, list):
            return []
        return [normalize_issue(it) for it in data if isinstance(it, dict)]

    async def create_issue(
        self, *, repo: str, title: str, body: str = ""
    ) -> GitHubIssue:
        """Create a new issue in a GitHub repository."""
        data = await self._request_any(
            "POST",
            f"repos/{repo}/issues",
            json_body={"title": title, "body": body},
        )
        return normalize_issue(data if isinstance(data, dict) else {})

    async def comment_issue(
        self, *, repo: str, issue_number: int, body: str
    ) -> GitHubComment:
        """Post a comment on a GitHub issue or pull request."""
        data = await self._request_any(
            "POST",
            f"repos/{repo}/issues/{issue_number}/comments",
            json_body={"body": body},
        )
        payload = data if isinstance(data, dict) else {}
        return GitHubComment(
            id=int(payload.get("id", 0)),
            body=str(payload.get("body", "")),
            html_url=str(payload.get("html_url", "")),
        )

    async def create_pr(
        self,
        *,
        repo: str,
        title: str,
        head: str,
        base: str,
        body: str = "",
    ) -> GitHubIssue:
        """Create a pull request in a GitHub repository."""
        data = await self._request_any(
            "POST",
            f"repos/{repo}/pulls",
            json_body={"title": title, "head": head, "base": base, "body": body},
        )
        return normalize_issue(data if isinstance(data, dict) else {})

    async def get_user(self) -> dict[str, Any]:
        """Fetch authenticated user for healthcheck."""
        data = await self._request_any("GET", "user")
        return data if isinstance(data, dict) else {}


__all__ = ["DEFAULT_GITHUB_BASE_URL", "GitHubClient"]
