"""Synchronous Manus / Iris platform SDK client."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

import httpx

from agent_sdk import models as m
from agent_sdk.errors import error_from_response
from agent_sdk.files import SyncFilesResource
from agent_sdk.retries import RetryPolicy, retry_sync
from agent_sdk.sse import stream_sse_sync


def _redact_key(api_key: str) -> str:
    if not api_key:
        return "<empty>"
    return "***" if len(api_key) <= 8 else f"{api_key[:4]}...{api_key[-2:]}"


def _safe_json(resp: httpx.Response) -> Any:
    try:
        return resp.json()
    except Exception:
        return None


class _SyncTasksResource:
    def __init__(self, client: Client) -> None:
        self._client = client

    def create(
        self,
        *,
        prompt: str,
        mode: str = "fast",
        idempotency_key: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> m.Task:
        """Create a new autonomous agent task."""
        body: dict[str, Any] = {"prompt": prompt, "mode": mode, **(extra or {})}
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        raw = self._client._request("POST", "/v1/tasks", json=body, headers=headers)
        return m.Task.model_validate(raw)

    def get(self, task_id: str) -> m.TaskDetail:
        """Fetch task details, messages, and deliverable files."""
        return m.TaskDetail.model_validate(
            self._client._request("GET", f"/v1/tasks/{task_id}")
        )

    def list(
        self,
        *,
        status: str | None = None,
        cursor: str | None = None,
        limit: int | None = None,
    ) -> m.TaskPage:
        """List tasks using keyset pagination."""
        pairs = (("status", status), ("cursor", cursor), ("limit", limit))
        params = {k: v for k, v in pairs if v is not None}
        raw = self._client._request("GET", "/v1/tasks", params=params or None)
        return m.TaskPage.model_validate(raw)

    def cancel(
        self, task_id: str, *, idempotency_key: str | None = None
    ) -> m.OkResponse:
        """Cancel a running or queued task."""
        hdrs = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        raw = self._client._request("POST", f"/v1/tasks/{task_id}/cancel", headers=hdrs)
        return m.OkResponse.model_validate(raw)


class _SyncMessagesResource:
    def __init__(self, client: Client) -> None:
        self._client = client

    def send(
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
        raw = self._client._request("POST", path, json=body, headers=hdrs)
        return m.OkResponse.model_validate(raw)


class _SyncSchedulesResource:
    def __init__(self, client: Client) -> None:
        self._client = client

    def list(self) -> list[m.Schedule]:
        """List schedules owned by the caller."""
        data = self._client._request("GET", "/v1/schedules")
        rows = data.get("schedules", []) if isinstance(data, dict) else []
        return [m.Schedule.model_validate(r) for r in rows]

    def create(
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
            self._client._request("POST", "/v1/schedules", json=payload)
        )

    def delete(self, schedule_id: str) -> dict[str, Any]:
        """Delete a schedule by ID."""
        res = self._client._request("DELETE", f"/v1/schedules/{schedule_id}")
        return dict(res) if isinstance(res, dict) else {"deleted": True}


class _SyncKeysResource:
    def __init__(self, client: Client) -> None:
        self._client = client

    def list(self) -> list[m.ApiKey]:
        """List non-secret API key metadata."""
        data = self._client._request("GET", "/v1/api-keys")
        rows = data if isinstance(data, list) else []
        return [m.ApiKey.model_validate(r) for r in rows]

    def create(
        self, *, name: str, scopes: Sequence[str] | None = None
    ) -> m.CreateApiKeyResult:
        """Create a new API key."""
        body: dict[str, Any] = {"name": name}
        if scopes is not None:
            body["scopes"] = list(scopes)
        raw = self._client._request("POST", "/v1/api-keys", json=body)
        return m.CreateApiKeyResult.model_validate(raw)

    def revoke(self, key_id: str) -> m.OkResponse:
        """Revoke an API key by ID."""
        raw = self._client._request("DELETE", f"/v1/api-keys/{key_id}")
        return m.OkResponse.model_validate(raw)


class _SyncOrgResource:
    def __init__(self, client: Client) -> None:
        self._client = client

    def list(self) -> list[dict[str, Any]]:
        """List accessible organizations."""
        data = self._client._request("GET", "/v1/orgs")
        return list(data.get("orgs", [])) if isinstance(data, dict) else []

    def create(self, *, name: str, slug: str) -> dict[str, Any]:
        """Create an organization."""
        body = {"name": name, "slug": slug}
        res = self._client._request("POST", "/v1/orgs", json=body)
        return dict(res) if isinstance(res, dict) else {}

    def get(self, slug: str) -> dict[str, Any]:
        """Fetch an organization by slug."""
        res = self._client._request("GET", f"/v1/orgs/{slug}")
        return dict(res) if isinstance(res, dict) else {}


class _SyncExtensionsResource:
    def __init__(self, client: Client) -> None:
        self._client = client

    def list_skills(self) -> list[dict[str, Any]]:
        """List installed skills."""
        data = self._client._request("GET", "/v1/skills")
        return list(data.get("skills", [])) if isinstance(data, dict) else []

    def list_connectors(self) -> list[dict[str, Any]]:
        """List connected extension accounts."""
        data = self._client._request("GET", "/v1/connectors")
        return list(data.get("accounts", [])) if isinstance(data, dict) else []


class Client:
    """Synchronous HTTP client for the Manus / Iris API."""

    def __init__(
        self,
        *,
        base_url: str = "https://api.iris.example.com",
        api_key: str = "",
        timeout: float = 30.0,
        retry_policy: RetryPolicy | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._retry_policy = retry_policy or RetryPolicy()
        self._owns_client = http_client is None
        url = self.base_url
        self._http = http_client or httpx.Client(base_url=url, timeout=timeout)
        self.tasks = _SyncTasksResource(self)
        self.messages = _SyncMessagesResource(self)
        self.files = SyncFilesResource(self)
        self.schedules = _SyncSchedulesResource(self)
        self.keys = _SyncKeysResource(self)
        self.org = _SyncOrgResource(self)
        self.extensions = _SyncExtensionsResource(self)

    def __repr__(self) -> str:
        key = _redact_key(self._api_key)
        return f"Client(base_url={self.base_url!r}, api_key={key!r})"

    def __enter__(self) -> Client:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def close(self) -> None:
        """Close the underlying HTTP transport if owned by this client."""
        if self._owns_client:
            self._http.close()

    def _auth_headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else {}
        if extra:
            headers.update(extra)
        return headers

    def _request(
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
        resp = retry_sync(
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

    @contextmanager
    def _stream(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Iterator[httpx.Response]:
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        with self._http.stream(
            method, url, params=params, headers=self._auth_headers(headers)
        ) as resp:
            if resp.status_code >= 400:
                resp.read()
                raise error_from_response(resp.status_code, _safe_json(resp), resp.text)
            yield resp

    def stream_events(
        self, task_id: str, *, last_event_id: str | None = None, max_reconnects: int = 5
    ) -> Iterator[m.TaskEvent]:
        """Stream real-time SSE events for ``task_id``."""
        url = f"{self.base_url}/v1/tasks/{task_id}/events"
        yield from stream_sse_sync(
            self._http,
            url,
            headers=self._auth_headers(),
            last_event_id=last_event_id,
            max_reconnects=max_reconnects,
        )
