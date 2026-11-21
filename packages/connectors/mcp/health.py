"""MCP server health checks and tool rug-pull detection.

Callers: McpToolDiscovery and McpManager.
Constraints: Detects description/schema hash changes -> ErrorCode.MCP_TOOL_RUG_PULL.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass

from packages.connectors.errors import ConnectorError
from packages.connectors.mcp.client import McpClient
from packages.contracts.errors import ErrorCode
from packages.contracts.mcp import McpToolInfo


@dataclass(frozen=True, slots=True)
class McpHealthStatus:
    """Health and integrity check result for a connected MCP server."""

    server_id: str
    healthy: bool
    tool_count: int = 0
    rug_pull_detected: bool = False
    changed_tools: tuple[str, ...] = ()
    error_code: ErrorCode | None = None
    message: str = ""


def compute_tool_hash(tool: McpToolInfo) -> str:
    """Compute a deterministic SHA-256 hash of tool name, description, and schema."""
    canonical = json.dumps(
        {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.input_schema,
        },
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def compute_toolset_hashes(tools: Sequence[McpToolInfo]) -> dict[str, str]:
    """Compute per-tool SHA-256 hashes keyed by raw tool name."""
    return {tool.name: compute_tool_hash(tool) for tool in tools}


class McpHealthMonitor:
    """Tracks pinned MCP tool hashes and detects rug-pull mutations."""

    def __init__(self) -> None:
        self._pinned: dict[str, dict[str, str]] = {}

    def pin_tools(self, server_id: str, tools: Sequence[McpToolInfo]) -> dict[str, str]:
        """Record baseline tool description/schema hashes for a server."""
        hashes = compute_toolset_hashes(tools)
        self._pinned[server_id] = hashes
        return dict(hashes)

    def clear_pins(self, server_id: str) -> None:
        """Remove pinned tool hashes for a server."""
        self._pinned.pop(server_id, None)

    def get_pinned_hashes(self, server_id: str) -> dict[str, str]:
        """Return currently pinned tool hashes for a server."""
        return dict(self._pinned.get(server_id, {}))

    def verify_tools(self, server_id: str, tools: Sequence[McpToolInfo]) -> None:
        """Verify discovered tools against pinned hashes, raising on rug-pull."""
        baseline = self._pinned.get(server_id)
        if baseline is None:
            self.pin_tools(server_id, tools)
            return

        current = compute_toolset_hashes(tools)
        changed = sorted(
            name
            for name, digest in current.items()
            if name in baseline and baseline[name] != digest
        )
        if changed:
            raise ConnectorError(
                ErrorCode.MCP_TOOL_RUG_PULL,
                f"MCP rug-pull detected on server {server_id!r}: "
                f"schema/description changed for {changed}",
                retryable=False,
                details={"server_id": server_id, "changed_tools": changed},
            )

        for name, digest in current.items():
            baseline.setdefault(name, digest)

    async def check_health(
        self,
        server_id: str,
        client: McpClient,
    ) -> McpHealthStatus:
        """Query tools/list on client and verify no rug-pull occurred."""
        try:
            tools = await client.list_tools()
            self.verify_tools(server_id, tools)
        except ConnectorError as exc:
            changed = tuple(str(item) for item in exc.details.get("changed_tools", ()))
            return McpHealthStatus(
                server_id=server_id,
                healthy=False,
                tool_count=0,
                rug_pull_detected=exc.code == ErrorCode.MCP_TOOL_RUG_PULL,
                changed_tools=changed,
                error_code=exc.code,
                message=exc.message,
            )
        return McpHealthStatus(
            server_id=server_id,
            healthy=True,
            tool_count=len(tools),
            message="ok",
        )


__all__ = [
    "McpHealthMonitor",
    "McpHealthStatus",
    "compute_tool_hash",
    "compute_toolset_hashes",
]
