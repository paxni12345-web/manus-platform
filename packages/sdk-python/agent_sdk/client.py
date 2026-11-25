"""Synchronous Manus / Iris platform SDK client."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

import httpx

from agent_sdk.errors import error_from_response
from agent_sdk.files import SyncFilesResource
from agent_sdk.models import (
    ApiKey,
    CreateApiKeyResult,
    OkResponse,
    Schedule,
    Task,
    TaskDetail,
    TaskEvent,
    TaskPage,
)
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
    ) -> Task:
        """Create a new autonomous agent task."""
        body: dict[str, Any] = {"prompt": prompt, "mode": mode, **(extra or {})}
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        return Task.model_validate(
            self._client._request("POST", "/v1/tasks", json=body, headers=headers)
        )

    def get(self, task_id: str) -> TaskDetail:
        """Fetch task details, messages, and deliverable files."""
        return TaskDetail.model_validate(
            self._client._request("GET", f"/v1/tasks/{task_id}")
        )

    def list(
        self,
        *,
        status: str | None = None,
        cursor: str | None = None,
        limit: int | None = None,
    ) -> TaskPage:
        """List tasks using keyset pagination."""
        params = {
            k: v
            for k, v in (("status", status), ("cursor", cursor), ("limit", limit))
            if v is not None
        }
        return TaskPage.model_validate(
            self._client._request("GET", "/v1/tasks", params=params or None)
        )

    def cancel(self, task_id: str, *, idempotency_key: str | None = None) -> OkResponse:
        """Cancel a running or queued task."""
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        return OkResponse.model_validate(
            self._client._request(
                "POST", f"/v1/tasks/{task_id}/cancel", headers=headers
            )
        )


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
    ) -> OkResponse:
        """Send a follow-up user message to a task."""
        body: dict[str, Any] = {"content": content}
        if attachments:
            body["attachments"] = attachments
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        return OkResponse.model_validate(
            self._client._request(
                "POST", f"/v1/tasks/{task_id}/messages", json=body, headers=headers
            )
        )


class _SyncSchedulesResource:
    def __init__(self, client: Client) -> None:
        self._client = client

    def list(self) -> list[Schedule]:
        """List schedules owned by the caller."""
        data = self._client._request("GET", "/v1/schedules")
        rows = data.get("schedules", []) if isinstance(data, dict) else []
        return [Schedule.model_validate(r) for r in rows]

    def create(
        self,
        *,
        name: str,
        cron_expr: str,
        prompt: str,
        timezone: str = "Asia/Bangkok",
    ) -> Schedule:
        """Create a new cron schedule."""
        payload = {
            "name": name,
            "cron_expr": cron_expr,
            "prompt": prompt,
            "timezone": timezone,
        }
        return Schedule.model_validate(
            self._client._request("POST", "/v1/schedules", json=payload)
        )

    def delete(self, schedule_id: str) -> dict[str, Any]:
        """Delete a schedule by ID."""
        res = self._client._request("DELETE", f"/v1/schedules/{schedule_id}")
        return dict(res) if isinstance(res, dict) else {"deleted": True}


class _SyncKeysResource:
    def __init__(self, client: Client) -> None:
        self._client = client

    def list(self) -> list[ApiKey]:
        """List non-secret API key metadata."""
        data = self._client._request("GET", "/v1/api-keys")
        rows = data if isinstance(data, list) else []
        return [ApiKey.model_validate(r) for r in rows]

    def create(
        self, *, name: str, scopes: Sequence[str] | None = None
    ) -> CreateApiKeyResult:
        """Create a new API key."""
        body: dict[str, Any] = {"name": name}
        if scopes is not None:
            body["scopes"] = list(scopes)
        return CreateApiKeyResult.model_validate(
            self._client._request("POST", "/v1/api-keys", json=body)
        )

    def revoke(self, key_id: str) -> OkResponse:
        """Revoke an API key by ID."""
        return OkResponse.model_validate(
            self._client._request("DELETE", f"/v1/api-keys/{key_id}")
        )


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
        self._http = http_client or httpx.Client(
            base_url=self.base_url, timeout=timeout
        )
        self.tasks = _SyncTasksResource(self)
        self.messages = _SyncMessagesResource(self)
        self.files = SyncFilesResource(self)
        self.schedules = _SyncSchedulesResource(self)
        self.keys = _SyncKeysResource(self)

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
    ) -> Iterator[TaskEvent]:
        """Stream real-time SSE events for ``task_id``."""
        url = f"{self.base_url}/v1/tasks/{task_id}/events"
        yield from stream_sse_sync(
            self._http,
            url,
            headers=self._auth_headers(),
            last_event_id=last_event_id,
            max_reconnects=max_reconnects,
        )
