"""High-level MCP manager coordinating server configs, transports, and tools.

Callers: Worker runtime tool assembly and API MCP endpoints.
Constraints: Enforces enabled flag, secret resolution, allowlist, and rug-pull checks.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from packages.connectors.errors import ConnectorError
from packages.connectors.mcp.adapter import BoundMcpTool
from packages.connectors.mcp.allowlist import assert_tool_allowed
from packages.connectors.mcp.client import McpClient
from packages.connectors.mcp.discovery import McpToolDiscovery
from packages.connectors.mcp.health import McpHealthMonitor, McpHealthStatus
from packages.connectors.mcp.secrets import McpSecretResolver
from packages.connectors.mcp.transports import (
    McpTransportBase,
    SandboxToolServerPort,
    create_transport,
)
from packages.contracts.errors import ErrorCode
from packages.contracts.mcp import McpServerConfig, McpTransport
from packages.contracts.tool import RiskLevel
from packages.security.untrusted_wrapper import wrap_untrusted

TransportFactory = Callable[
    [McpServerConfig, dict[str, str]],
    McpTransportBase,
]


class McpManager:
    """Manages registered MCP servers, active clients, discovery, and invocation."""

    def __init__(
        self,
        *,
        sandbox: SandboxToolServerPort | None = None,
        secret_resolver: McpSecretResolver | None = None,
        health_monitor: McpHealthMonitor | None = None,
        discovery: McpToolDiscovery | None = None,
        transport_factory: TransportFactory | None = None,
        deny_by_default: bool = True,
    ) -> None:
        self._sandbox = sandbox
        self._secrets = secret_resolver
        self._health = health_monitor or McpHealthMonitor()
        self._discovery = discovery or McpToolDiscovery(
            health_monitor=self._health,
            deny_by_default=deny_by_default,
        )
        self._transport_factory = transport_factory
        self._deny_by_default = deny_by_default
        self._servers: dict[str, tuple[McpServerConfig, str]] = {}
        self._clients: dict[str, McpClient] = {}

    def register_server(
        self,
        config: McpServerConfig,
        *,
        owner_id: str,
    ) -> None:
        """Register or update an MCP server configuration for an owner."""
        self._servers[config.id] = (config, owner_id)

    async def unregister_server(self, server_id: str) -> None:
        """Disconnect and remove a registered MCP server."""
        self._servers.pop(server_id, None)
        self._discovery.invalidate(server_id)
        self._health.clear_pins(server_id)
        client = self._clients.pop(server_id, None)
        if client is not None:
            await client.close()

    def list_servers(self, *, owner_id: str | None = None) -> list[McpServerConfig]:
        """List registered server configs, optionally filtered by owner_id."""
        return [
            cfg
            for cfg, oid in self._servers.values()
            if owner_id is None or oid == owner_id
        ]

    async def connect_server(
        self,
        server_id: str,
        *,
        risk: RiskLevel = RiskLevel.medium,
        force_refresh: bool = False,
    ) -> list[BoundMcpTool]:
        """Connect to a registered MCP server and return its bound allowed tools."""
        config, owner_id = self._get_server_entry(server_id)
        if not config.enabled:
            raise ConnectorError(
                ErrorCode.TOOL_POLICY_DENIED,
                f"MCP server {config.name!r} is disabled",
                retryable=False,
            )

        client = self._clients.get(server_id)
        if client is None or not client.initialized:
            env = self._resolve_server_env(config, owner_id=owner_id)
            transport = self._build_transport(config, env)
            client = McpClient(transport, server_name=config.name)
            await client.connect()
            self._clients[server_id] = client

        return await self._discovery.discover_bound_tools(
            config,
            client,
            risk=risk,
            force_refresh=force_refresh,
        )

    async def call_tool(
        self,
        server_id: str,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
    ) -> str:
        """Invoke an allowed tool on a connected MCP server, wrapped as untrusted."""
        config, _ = self._get_server_entry(server_id)
        assert_tool_allowed(
            config,
            tool_name,
            deny_by_default=self._deny_by_default,
        )
        client = self._clients.get(server_id)
        if client is None or not client.initialized:
            await self.connect_server(server_id)
            client = self._clients[server_id]
        raw = await client.call_tool(tool_name, arguments)
        return wrap_untrusted(raw, source=f"mcp:{config.name}:{tool_name}")

    async def healthcheck(self, server_id: str) -> McpHealthStatus:
        """Run a health and rug-pull integrity check for a registered server."""
        self._get_server_entry(server_id)
        client = self._clients.get(server_id)
        if client is None or not client.initialized:
            return McpHealthStatus(
                server_id=server_id,
                healthy=False,
                error_code=ErrorCode.MCP_SERVER_UNREACHABLE,
                message="MCP server is not connected",
            )
        return await self._health.check_health(server_id, client)

    async def close_all(self) -> None:
        """Close all active MCP client connections."""
        for client in self._clients.values():
            await client.close()
        self._clients.clear()

    def _get_server_entry(self, server_id: str) -> tuple[McpServerConfig, str]:
        entry = self._servers.get(server_id)
        if entry is None:
            raise ConnectorError(
                ErrorCode.MCP_INVALID_CONFIG,
                f"Unknown MCP server: {server_id!r}",
                retryable=False,
            )
        return entry

    def _resolve_server_env(
        self,
        config: McpServerConfig,
        *,
        owner_id: str,
    ) -> dict[str, str]:
        if not config.env_refs:
            return {}
        if self._secrets is None:
            raise ConnectorError(
                ErrorCode.CONNECTOR_AUTH_REQUIRED,
                "McpSecretResolver required to resolve server env_refs",
                retryable=False,
            )
        return self._secrets.resolve_env(config.env_refs, owner_id=owner_id)

    def _build_transport(
        self,
        config: McpServerConfig,
        env: dict[str, str],
    ) -> McpTransportBase:
        if self._transport_factory is not None:
            return self._transport_factory(config, env)
        headers: dict[str, str] | None = None
        if config.transport != McpTransport.stdio and env:
            token = env.get("MCP_BEARER_TOKEN") or env.get("API_TOKEN")
            if token:
                headers = {"Authorization": f"Bearer {token}"}
        return create_transport(
            config,
            sandbox=self._sandbox,
            env=env,
            headers=headers,
        )


__all__ = ["McpManager", "TransportFactory"]
