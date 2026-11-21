"""MCP transport protocol, implementations, and transport factory.

Callers: McpClient, McpManager, and packages.connectors.mcp.
Constraints: stdio runs strictly via SandboxToolServerPort; http/sse enforce SSRF guard.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from packages.connectors.errors import ConnectorError
from packages.connectors.mcp.transports.http import HttpMcpTransport
from packages.connectors.mcp.transports.sse import SseMcpTransport
from packages.connectors.mcp.transports.stdio import (
    SandboxToolServerPort,
    StdioMcpTransport,
)
from packages.contracts.errors import ErrorCode
from packages.contracts.mcp import McpServerConfig, McpTransport


@runtime_checkable
class McpTransportBase(Protocol):
    """Protocol implemented by all MCP client transports."""

    @property
    def connected(self) -> bool:
        """Return whether the transport is connected."""

    async def connect(self) -> None:
        """Establish the transport connection."""

    async def send(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Send a JSON-RPC 2.0 request and return the response dictionary."""

    async def close(self) -> None:
        """Close the transport and release resources."""


def create_transport(
    config: McpServerConfig,
    *,
    sandbox: SandboxToolServerPort | None = None,
    env: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
) -> McpTransportBase:
    """Instantiate the appropriate MCP transport for a validated server config."""
    if config.transport == McpTransport.stdio:
        if sandbox is None:
            raise ConnectorError(
                ErrorCode.MCP_INVALID_CONFIG,
                "stdio MCP transport requires a SandboxToolServerPort",
            )
        return StdioMcpTransport(config, sandbox=sandbox, env=env)
    if config.transport == McpTransport.http:
        return HttpMcpTransport(config, headers=headers)
    if config.transport == McpTransport.sse:
        return SseMcpTransport(config, headers=headers)
    raise ConnectorError(
        ErrorCode.MCP_INVALID_CONFIG,
        f"Unsupported MCP transport: {config.transport!r}",
    )


__all__ = [
    "HttpMcpTransport",
    "McpTransportBase",
    "SandboxToolServerPort",
    "SseMcpTransport",
    "StdioMcpTransport",
    "create_transport",
]
