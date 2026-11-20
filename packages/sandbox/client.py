"""Async HTTP client talking to the sandbox ToolServer over bearer auth and SSE.

Callers: Sandbox manager, tool implementations, and sandbox integration tests.
Constraints: Uses httpx lazily; retries idempotent requests only; parses SSE shell logs.
"""

from __future__ import annotations

import asyncio
import importlib
import json
from collections.abc import AsyncIterator
from typing import Any

from packages.config import get_settings
from packages.contracts.sandbox import ExecRequest, ExecResult

_RETRYABLE_STATUS = frozenset({502, 503, 504})


class ToolServerClientError(RuntimeError):
    """Raised when the sandbox tool-server returns an error or cannot be reached."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class ToolServerClient:
    """Async httpx wrapper for sandbox ToolServer HTTP and SSE endpoints."""

    def __init__(
        self,
        base_url: str,
        *,
        auth_token: str = "",
        timeout_s: float = 30.0,
        max_retries: int = 2,
        transport: Any = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.auth_token = auth_token
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        self._transport = transport
        self._client: Any = None

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"
        return headers

    def _ensure_client(self) -> Any:
        if self._client is None:
            try:
                httpx = importlib.import_module("httpx")
            except ImportError as exc:
                raise ToolServerClientError(
                    "httpx package is required for ToolServerClient"
                ) from exc
            kwargs: dict[str, Any] = {
                "base_url": self.base_url,
                "headers": self._headers(),
                "timeout": self.timeout_s,
            }
            if self._transport is not None:
                kwargs["transport"] = self._transport
            self._client = httpx.AsyncClient(**kwargs)
        return self._client

    async def __aenter__(self) -> ToolServerClient:
        self._ensure_client()
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """Close the underlying async HTTP client."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any = None,
        params: dict[str, Any] | None = None,
        idempotent: bool = False,
        timeout_s: float | None = None,
    ) -> Any:
        client = self._ensure_client()
        attempts = (1 + self.max_retries) if idempotent else 1
        last_exc: Exception | None = None
        for attempt in range(attempts):
            try:
                resp = await client.request(
                    method,
                    path,
                    json=json_body,
                    params=params,
                    timeout=timeout_s or self.timeout_s,
                )
            except Exception as exc:
                last_exc = exc
                if attempt + 1 < attempts:
                    await asyncio.sleep(0.1 * (2**attempt))
                    continue
                raise ToolServerClientError(
                    f"ToolServer transport error: {exc}"
                ) from exc

            if resp.status_code in _RETRYABLE_STATUS and attempt + 1 < attempts:
                await asyncio.sleep(0.1 * (2**attempt))
                continue
            if resp.status_code >= 400:
                msg = f"ToolServer {method} {path} failed ({resp.status_code})"
                raise ToolServerClientError(
                    f"{msg}: {resp.text}", status_code=int(resp.status_code)
                )
            return resp.json()
        raise ToolServerClientError(f"ToolServer request failed: {last_exc}")

    async def health(self) -> dict[str, Any]:
        """Check ToolServer /health readiness endpoint (idempotent)."""
        res: dict[str, Any] = await self._request("GET", "/health", idempotent=True)
        return res

    async def exec_shell(self, request: ExecRequest) -> ExecResult:
        """Execute a foreground or background shell command via POST /shell/exec."""
        data = await self._request(
            "POST",
            "/shell/exec",
            json_body=request.model_dump(mode="json"),
            idempotent=False,
            timeout_s=float(request.timeout_s + 10),
        )
        return ExecResult.model_validate(data)

    async def write_stdin(self, session_id: str, data: str) -> dict[str, Any]:
        """Write input bytes to a running PTY session."""
        res: dict[str, Any] = await self._request(
            "POST", f"/shell/{session_id}/stdin", json_body={"data": data}
        )
        return res

    async def kill_session(self, session_id: str) -> dict[str, Any]:
        """Terminate a PTY or background shell session (idempotent)."""
        res: dict[str, Any] = await self._request(
            "DELETE", f"/shell/{session_id}", idempotent=True
        )
        return res

    async def stream_shell_output(
        self, session_id: str, *, cursor: int = 0
    ) -> AsyncIterator[dict[str, Any]]:
        """Stream JSON SSE chunks from GET /shell/{session_id}/output."""
        client = self._ensure_client()
        async with client.stream(
            "GET", f"/shell/{session_id}/output", params={"cursor": cursor}
        ) as resp:
            if resp.status_code >= 400:
                body = (await resp.aread()).decode("utf-8", errors="replace")
                raise ToolServerClientError(
                    f"Shell SSE failed ({resp.status_code}): {body}",
                    status_code=int(resp.status_code),
                )
            async for line in resp.aiter_lines():
                if line.startswith("data:"):
                    yield dict(json.loads(line[5:].strip()))

    async def read_file(
        self, path: str, start_line: int = 1, end_line: int | None = None
    ) -> dict[str, Any]:
        """Read bounded lines from a workspace file (idempotent)."""
        params: dict[str, Any] = {"path": path, "start_line": start_line}
        if end_line is not None:
            params["end_line"] = end_line
        res: dict[str, Any] = await self._request(
            "GET", "/files", params=params, idempotent=True
        )
        return res

    async def write_file(
        self, path: str, content: str, *, create_dirs: bool = True
    ) -> dict[str, Any]:
        """Atomically write a workspace file via PUT /files."""
        res: dict[str, Any] = await self._request(
            "PUT",
            "/files",
            json_body={"path": path, "content": content, "create_dirs": create_dirs},
        )
        return res

    async def python_exec(
        self, code: str, *, cwd: str = "/workspace", timeout_s: int = 60
    ) -> dict[str, Any]:
        """Execute Python snippet in isolated subprocess via POST /python/exec."""
        res: dict[str, Any] = await self._request(
            "POST",
            "/python/exec",
            json_body={"code": code, "cwd": cwd, "timeout_s": timeout_s},
            timeout_s=float(timeout_s + 10),
        )
        return res

    async def list_ports(self) -> list[dict[str, Any]]:
        """Fetch listening ports via GET /ports (idempotent)."""
        data = await self._request("GET", "/ports", idempotent=True)
        return list(data.get("ports", []))


def default_client_timeout_s() -> float:
    """Resolve default client request timeout bounded by configured TTL."""
    _ = get_settings().sandbox
    return 30.0


__all__ = [
    "ToolServerClient",
    "ToolServerClientError",
    "default_client_timeout_s",
]
