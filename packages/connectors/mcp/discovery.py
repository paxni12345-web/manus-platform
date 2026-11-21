"""MCP tool discovery with allowlist filtering, rug-pull checks, and caching.

Callers: McpManager.
Constraints: Enforces allowlist and health pin verification before adapting tools.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from packages.connectors.mcp.adapter import BoundMcpTool, adapt_mcp_tool
from packages.connectors.mcp.allowlist import filter_allowed_tools
from packages.connectors.mcp.client import McpClient
from packages.connectors.mcp.health import McpHealthMonitor
from packages.contracts.mcp import McpServerConfig, McpToolInfo
from packages.contracts.tool import RiskLevel


@dataclass(slots=True)
class _DiscoveryCacheEntry:
    tools: list[McpToolInfo]
    fetched_at: float


class McpToolDiscovery:
    """Discovers, filters, verifies, and adapts tools from an MCP server."""

    def __init__(
        self,
        *,
        health_monitor: McpHealthMonitor | None = None,
        cache_ttl_s: float = 60.0,
        deny_by_default: bool = True,
    ) -> None:
        self._health = health_monitor or McpHealthMonitor()
        self._cache_ttl_s = cache_ttl_s
        self._deny_by_default = deny_by_default
        self._cache: dict[str, _DiscoveryCacheEntry] = {}

    @property
    def health_monitor(self) -> McpHealthMonitor:
        """Return the underlying McpHealthMonitor."""
        return self._health

    def invalidate(self, server_id: str) -> None:
        """Invalidate cached tool discovery results for a server."""
        self._cache.pop(server_id, None)

    async def discover_raw(
        self,
        config: McpServerConfig,
        client: McpClient,
        *,
        force_refresh: bool = False,
    ) -> list[McpToolInfo]:
        """Fetch tools from MCP server, verify rug-pull hashes, and apply allowlist."""
        now = time.monotonic()
        cached = self._cache.get(config.id)
        if (
            not force_refresh
            and cached is not None
            and (now - cached.fetched_at) < self._cache_ttl_s
        ):
            raw_tools = list(cached.tools)
        else:
            raw_tools = await client.list_tools()
            self._health.verify_tools(config.id, raw_tools)
            self._cache[config.id] = _DiscoveryCacheEntry(
                tools=list(raw_tools),
                fetched_at=now,
            )

        return filter_allowed_tools(
            raw_tools,
            config.allowed_tools,
            deny_by_default=self._deny_by_default,
        )

    async def discover_bound_tools(
        self,
        config: McpServerConfig,
        client: McpClient,
        *,
        risk: RiskLevel = RiskLevel.medium,
        force_refresh: bool = False,
    ) -> list[BoundMcpTool]:
        """Discover allowed tools and adapt them into BoundMcpTool instances."""
        allowed = await self.discover_raw(
            config,
            client,
            force_refresh=force_refresh,
        )
        return [
            adapt_mcp_tool(
                config=config,
                tool=tool,
                client=client,
                risk=risk,
                deny_by_default=self._deny_by_default,
            )
            for tool in allowed
        ]


__all__ = ["McpToolDiscovery"]
