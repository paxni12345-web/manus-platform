"""Asynchronous Manus / Iris platform SDK client."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from typing import Any

import httpx

from agent_sdk import models as m
from agent_sdk.client import _redact_key, _safe_json
from agent_sdk.errors import error_from_response
from agent_sdk.files import AsyncFilesResource
from agent_sdk.retries import RetryPolicy, retry_async
from agent_sdk.sse import stream_sse_async


class _AsyncTasksResource:
    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    async def create(
        self,
        *,
        prompt: str,
        mode: str = "fast",
        idempotency_key: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> m.Task:
        """Create a new autonomous agent task."""
        body: dict[str, Any] = {"prompt": prompt, "mode": mode, **(extra or {})}
        hdrs = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        raw = await self._client._request("POST", "/v1/tasks", json=body, headers=hdrs)
        return m.Task.model_validate(raw)

    async def get(self, task_id: str) -> m.TaskDetail:
        """Fetch task details, messages, and deliverable files."""
        return m.TaskDetail.model_validate(
            await self._client._request("GET", f"/v1/tasks/{task_id}")
        )

    async def list(
        self,
        *,
        status: str | None = None,
        cursor: str | None = None,
        limit: int | None = None,
    ) -> m.TaskPage:
        """List tasks using keyset pagination."""
        pairs = (("status", status), ("cursor", cursor), ("limit", limit))
        params = {k: v for k, v in pairs if v is not None}
        raw = await self._client._request("GET", "/v1/tasks", params=params or None)
        return m.TaskPage.model_validate(raw)

    async def cancel(
        self, task_id: str, *, idempotency_key: str | None = None
    ) -> m.OkResponse:
        """Cancel a running or queued task."""
        hdrs = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        path = f"/v1/tasks/{task_id}/cancel"
        return m.OkResponse.model_validate(
            await self._client._request("POST", path, headers=hdrs)
        )


class _AsyncMessagesResource:
    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    async def send(
        self,
        task_id: str,
        *,
        content: str,
        attachments: list[str] | None = None,
        idempotency_key: str | None = None,
    ) -> m.OkResponse:
        """Send a follow-up user message to a task."""
        body: dict[str, Any] = {"content": content}
        if attachments:
            body["attachments"] = attachments
        hdrs = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        path = f"/v1/tasks/{task_id}/messages"
        raw = await self._client._request("POST", path, json=body, headers=hdrs)
        return m.OkResponse.model_validate(raw)


class _AsyncSchedulesResource:
    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    async def list(self) -> list[m.Schedule]:
        """List schedules owned by the caller."""
        data = await self._client._request("GET", "/v1/schedules")
        rows = data.get("schedules", []) if isinstance(data, dict) else []
        return [m.Schedule.model_validate(r) for r in rows]

    async def create(
        self,
        *,
        name: str,
        cron_expr: str,
        prompt: str,
        timezone: str = "Asia/Bangkok",
    ) -> m.Schedule:
        """Create a new cron schedule."""
        payload = {
            "name": name,
            "cron_expr": cron_expr,
            "prompt": prompt,
            "timezone": timezone,
        }
        return m.Schedule.model_validate(
            await self._client._request("POST", "/v1/schedules", json=payload)
        )

    async def delete(self, schedule_id: str) -> dict[str, Any]:
        """Delete a schedule by ID."""
        res = await self._client._request("DELETE", f"/v1/schedules/{schedule_id}")
        return dict(res) if isinstance(res, dict) else {"deleted": True}


class _AsyncKeysResource:
    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    async def list(self) -> list[m.ApiKey]:
        """List non-secret API key metadata."""
        data = await self._client._request("GET", "/v1/api-keys")
        rows = data if isinstance(data, list) else []
        return [m.ApiKey.model_validate(r) for r in rows]

    async def create(
        self, *, name: str, scopes: Sequence[str] | None = None
    ) -> m.CreateApiKeyResult:
        """Create a new API key."""
        body: dict[str, Any] = {"name": name}
        if scopes is not None:
            body["scopes"] = list(scopes)
        return m.CreateApiKeyResult.model_validate(
            await self._client._request("POST", "/v1/api-keys", json=body)
        )

    async def revoke(self, key_id: str) -> m.OkResponse:
        """Revoke an API key by ID."""
        res = await self._client._request("DELETE", f"/v1/api-keys/{key_id}")
        return m.OkResponse.model_validate(res)


class _AsyncOrgResource:
    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    async def list(self) -> list[dict[str, Any]]:
        """List accessible organizations."""
        data = await self._client._request("GET", "/v1/orgs")
        return list(data.get("orgs", [])) if isinstance(data, dict) else []

    async def create(self, *, name: str, slug: str) -> dict[str, Any]:
        """Create an organization."""
        body = {"name": name, "slug": slug}
        res = await self._client._request("POST", "/v1/orgs", json=body)
        return dict(res) if isinstance(res, dict) else {}

    async def get(self, slug: str) -> dict[str, Any]:
        """Fetch an organization by slug."""
        res = await self._client._request("GET", f"/v1/orgs/{slug}")
        return dict(res) if isinstance(res, dict) else {}


class _AsyncExtensionsResource:
    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    async def list_skills(self) -> list[dict[str, Any]]:
        """List installed skills."""
        data = await self._client._request("GET", "/v1/skills")
        return list(data.get("skills", [])) if isinstance(data, dict) else []

    async def list_connectors(self) -> list[dict[str, Any]]:
        """List connected extension accounts."""
        data = await self._client._request("GET", "/v1/connectors")
        return list(data.get("accounts", [])) if isinstance(data, dict) else []


class AsyncClient:
    """Asynchronous HTTP client for the Manus / Iris API."""

    def __init__(
        self,
        *,
        base_url: str = "https://api.iris.example.com",
        api_key: str = "",
        timeout: float = 30.0,
        retry_policy: RetryPolicy | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._retry_policy = retry_policy or RetryPolicy()
        self._owns_client = http_client is None
        url = self.base_url
        self._http = http_client or httpx.AsyncClient(base_url=url, timeout=timeout)
        self.tasks = _AsyncTasksResource(self)
        self.messages = _AsyncMessagesResource(self)
        self.files = AsyncFilesResource(self)
        self.schedules = _AsyncSchedulesResource(self)
        self.keys = _AsyncKeysResource(self)
        self.org = _AsyncOrgResource(self)
        self.extensions = _AsyncExtensionsResource(self)

    def __repr__(self) -> str:
        key = _redact_key(self._api_key)
        return f"AsyncClient(base_url={self.base_url!r}, api_key={key!r})"

    async def __aenter__(self) -> AsyncClient:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """Close the underlying async HTTP transport if owned by this client."""
        if self._owns_client:
            await self._http.aclose()

    def _auth_headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers: dict[str, str] = {}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        if extra:
            headers.update(extra)
        return headers

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        content: bytes | None = None,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        merged = self._auth_headers(headers)
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        resp = await retry_async(
            lambda: self._http.request(
                method, url, json=json, content=content, params=params, headers=merged
            ),
            method=method,
            headers=merged,
            policy=self._retry_policy,
        )
        if resp.status_code >= 400:
            raise error_from_response(
                resp.status_code, _safe_json(resp), resp.text or "Failed"
            )
        return _safe_json(resp) or {}

    @asynccontextmanager
    async def _stream(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> AsyncIterator[httpx.Response]:
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        async with self._http.stream(
            method, url, params=params, headers=self._auth_headers(headers)
        ) as resp:
            if resp.status_code >= 400:
                await resp.aread()
                raise error_from_response(resp.status_code, _safe_json(resp), resp.text)
            yield resp

    async def stream_events(
        self,
        task_id: str,
        *,
        last_event_id: str | None = None,
        max_reconnects: int = 5,
    ) -> AsyncIterator[m.TaskEvent]:
        """Stream real-time SSE events for ``task_id``."""
        url = f"{self.base_url}/v1/tasks/{task_id}/events"
        async for ev in stream_sse_async(
            self._http,
            url,
            headers=self._auth_headers(),
            last_event_id=last_event_id,
            max_reconnects=max_reconnects,
        ):
            yield ev
