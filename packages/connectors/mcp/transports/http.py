"""HTTPS Streamable HTTP MCP transport with SSRF protection.

Callers: McpClient, McpManager, and transports factory.
Constraints: Enforces https:// and validates URLs via packages.security.ssrf_guard.
"""

from __future__ import annotations

from typing import Any

import httpx

from packages.connectors.errors import ConnectorError
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.mcp import McpServerConfig, McpTransport
from packages.security.ssrf_guard import PinnedEndpoint, ResolverFn, validate_url


class HttpMcpTransport:
    """MCP JSON-RPC 2.0 transport over HTTPS with SSRF validation."""

    def __init__(
        self,
        config: McpServerConfig,
        *,
        client: httpx.AsyncClient | None = None,
        headers: dict[str, str] | None = None,
        timeout_s: float = 30.0,
        max_response_bytes: int = 5 * 1024 * 1024,
        resolver: ResolverFn | None = None,
        resolve_dns: bool = True,
    ) -> None:
        if config.transport != McpTransport.http:
            raise ConnectorError(
                ErrorCode.MCP_INVALID_CONFIG,
                f"Expected http transport, got {config.transport.value!r}",
            )
        if not config.url or not config.url.startswith("https://"):
            raise ConnectorError(
                ErrorCode.MCP_INVALID_CONFIG,
                "HTTP MCP server requires an https:// URL",
            )
        self._config = config
        self._url = config.url
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            timeout=timeout_s,
            follow_redirects=False,
        )
        self._headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            **(headers or {}),
        }
        self._max_response_bytes = max_response_bytes
        self._resolver = resolver
        self._resolve_dns = resolve_dns
        self._pinned: PinnedEndpoint | None = None
        self._connected = False

    @property
    def connected(self) -> bool:
        """Return whether the transport has passed SSRF validation and connected."""
        return self._connected

    @property
    def pinned_endpoint(self) -> PinnedEndpoint | None:
        """Return the SSRF-validated endpoint metadata."""
        return self._pinned

    def _validate_target(self) -> PinnedEndpoint:
        try:
            endpoint = validate_url(
                self._url,
                resolver=self._resolver,
                resolve_dns=self._resolve_dns,
            )
        except AppError as exc:
            raise ConnectorError(
                ErrorCode.TOOL_POLICY_DENIED,
                f"SSRF guard blocked MCP URL for {self._config.name!r}: {exc.message}",
                retryable=False,
                details={"server_id": self._config.id},
            ) from exc
        if endpoint.scheme != "https":
            raise ConnectorError(
                ErrorCode.MCP_INVALID_CONFIG,
                "HTTP MCP transport requires https://",
            )
        return endpoint

    async def connect(self) -> None:
        """Validate target URL against SSRF rules and mark transport connected."""
        self._pinned = self._validate_target()
        self._connected = True

    async def send(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Send a JSON-RPC request over HTTPS and return the decoded JSON dict."""
        if not self._connected:
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"HTTP MCP transport for {self._config.name!r} is not connected",
                retryable=True,
            )
        self._pinned = self._validate_target()

        try:
            resp = await self._client.post(
                self._url,
                json=payload,
                headers=self._headers,
            )
        except httpx.HTTPError as exc:
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"HTTP MCP request failed for {self._config.name!r}",
                retryable=True,
                details={"server_id": self._config.id},
            ) from exc

        if 300 <= resp.status_code < 400:
            raise ConnectorError(
                ErrorCode.TOOL_POLICY_DENIED,
                f"HTTP redirects are disallowed for MCP server {self._config.name!r}",
                retryable=False,
            )

        if len(resp.content) > self._max_response_bytes:
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"HTTP MCP response exceeded {self._max_response_bytes} bytes",
                retryable=False,
            )

        if resp.status_code >= 400:
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"HTTP MCP server {self._config.name!r} returned {resp.status_code}",
                retryable=resp.status_code >= 500 or resp.status_code == 429,
                details={"status_code": resp.status_code},
            )

        try:
            data = resp.json()
        except ValueError as exc:
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"Invalid JSON response from HTTP MCP server {self._config.name!r}",
                retryable=False,
            ) from exc

        if not isinstance(data, dict):
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                "MCP JSON-RPC response must be a JSON object",
                retryable=False,
            )
        return data

    async def close(self) -> None:
        """Close the underlying httpx client if owned by this transport."""
        self._connected = False
        if self._owns_client:
            await self._client.aclose()


__all__ = ["HttpMcpTransport"]
