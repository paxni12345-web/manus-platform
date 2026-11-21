"""HTTPS Server-Sent Events (SSE) MCP transport with SSRF protection.

Callers: McpClient, McpManager, and transports factory.
Constraints: Enforces https:// and validates both SSE and message URLs via ssrf_guard.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import urljoin

import httpx

from packages.connectors.errors import ConnectorError
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.mcp import McpServerConfig, McpTransport
from packages.security.ssrf_guard import ResolverFn, validate_url


class SseMcpTransport:
    """MCP JSON-RPC 2.0 transport over HTTPS SSE + POST message endpoint."""

    def __init__(
        self,
        config: McpServerConfig,
        *,
        client: httpx.AsyncClient | None = None,
        headers: dict[str, str] | None = None,
        timeout_s: float = 30.0,
        resolver: ResolverFn | None = None,
        resolve_dns: bool = True,
    ) -> None:
        if config.transport != McpTransport.sse:
            raise ConnectorError(
                ErrorCode.MCP_INVALID_CONFIG,
                f"Expected sse transport, got {config.transport.value!r}",
            )
        if not config.url or not config.url.startswith("https://"):
            raise ConnectorError(
                ErrorCode.MCP_INVALID_CONFIG,
                "SSE MCP server requires an https:// URL",
            )
        self._config = config
        self._sse_url = config.url
        self._message_url: str | None = None
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            timeout=timeout_s,
            follow_redirects=False,
        )
        self._headers = dict(headers or {})
        self._resolver = resolver
        self._resolve_dns = resolve_dns
        self._connected = False

    @property
    def connected(self) -> bool:
        """Return whether the SSE transport has connected and resolved its endpoint."""
        return self._connected

    @property
    def message_url(self) -> str | None:
        """Return the resolved POST message endpoint URL."""
        return self._message_url

    def _validate_https(self, url: str) -> None:
        if not url.startswith("https://"):
            raise ConnectorError(
                ErrorCode.MCP_INVALID_CONFIG,
                f"SSE MCP endpoint must use https://, got {url!r}",
            )
        try:
            validate_url(
                url,
                resolver=self._resolver,
                resolve_dns=self._resolve_dns,
            )
        except AppError as exc:
            raise ConnectorError(
                ErrorCode.TOOL_POLICY_DENIED,
                f"SSRF guard blocked SSE MCP URL: {exc.message}",
                retryable=False,
                details={"server_id": self._config.id},
            ) from exc

    async def connect(self) -> None:
        """Validate SSE URL, fetch initial SSE handshake, and discover message URL."""
        self._validate_https(self._sse_url)
        try:
            resp = await self._client.get(
                self._sse_url,
                headers={"Accept": "text/event-stream", **self._headers},
            )
        except httpx.HTTPError as exc:
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"SSE MCP handshake failed for {self._config.name!r}",
                retryable=True,
            ) from exc

        if resp.status_code >= 400:
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"SSE MCP server {self._config.name!r} returned {resp.status_code}",
                retryable=resp.status_code >= 500 or resp.status_code == 429,
            )

        endpoint_path = _extract_sse_endpoint(resp.text)
        target_url = (
            urljoin(self._sse_url, endpoint_path) if endpoint_path else self._sse_url
        )
        self._validate_https(target_url)
        self._message_url = target_url
        self._connected = True

    async def send(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST a JSON-RPC payload to the SSE message endpoint and parse response."""
        if not self._connected or self._message_url is None:
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"SSE MCP transport for {self._config.name!r} is not connected",
                retryable=True,
            )
        self._validate_https(self._message_url)

        try:
            resp = await self._client.post(
                self._message_url,
                json=payload,
                headers={"Content-Type": "application/json", **self._headers},
            )
        except httpx.HTTPError as exc:
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"SSE MCP request failed for {self._config.name!r}",
                retryable=True,
            ) from exc

        if resp.status_code >= 400:
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"SSE MCP server {self._config.name!r} returned {resp.status_code}",
                retryable=resp.status_code >= 500 or resp.status_code == 429,
            )

        content_type = resp.headers.get("content-type", "").lower()
        if "text/event-stream" in content_type:
            return _parse_sse_jsonrpc(resp.text, server_name=self._config.name)

        try:
            data = resp.json()
        except ValueError as exc:
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"Invalid JSON from SSE MCP server {self._config.name!r}",
                retryable=False,
            ) from exc
        if not isinstance(data, dict):
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                "SSE MCP response must be a JSON object",
                retryable=False,
            )
        return data

    async def close(self) -> None:
        """Close the underlying httpx client if owned by this transport."""
        self._connected = False
        self._message_url = None
        if self._owns_client:
            await self._client.aclose()


def _extract_sse_endpoint(body: str) -> str | None:
    event_name: str | None = None
    for raw_line in body.splitlines():
        line = raw_line.strip()
        if not line:
            event_name = None
            continue
        if line.startswith("event:"):
            event_name = line.removeprefix("event:").strip()
        elif line.startswith("data:") and event_name in {None, "endpoint"}:
            data = line.removeprefix("data:").strip()
            if data and not data.startswith("{"):
                return data
    return None


def _parse_sse_jsonrpc(body: str, *, server_name: str) -> dict[str, Any]:
    for raw_line in body.splitlines():
        line = raw_line.strip()
        if not line.startswith("data:"):
            continue
        payload = line.removeprefix("data:").strip()
        try:
            parsed = json.loads(payload)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed
    raise ConnectorError(
        ErrorCode.MCP_SERVER_UNREACHABLE,
        f"No valid JSON-RPC event in SSE stream for {server_name!r}",
        retryable=False,
    )


__all__ = ["SseMcpTransport"]
