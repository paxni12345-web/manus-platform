"""Per-server MCP tool allowlist enforcement.

Callers: McpToolDiscovery, McpToolAdapter, and McpManager.
Constraints: Fail-closed by default when allowed_tools is empty unless overridden.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from fnmatch import fnmatchcase

from packages.connectors.errors import ConnectorError
from packages.contracts.errors import ErrorCode
from packages.contracts.mcp import McpServerConfig, McpToolInfo


def is_tool_allowed(
    tool_name: str,
    allowed_tools: Sequence[str],
    *,
    deny_by_default: bool = True,
) -> bool:
    """Return True if tool_name matches an entry in allowed_tools."""
    cleaned = tool_name.strip()
    if not cleaned:
        return False
    if not allowed_tools:
        return not deny_by_default
    for pattern in allowed_tools:
        pat = pattern.strip()
        if not pat:
            continue
        if cleaned == pat or fnmatchcase(cleaned, pat):
            return True
    return False


def filter_allowed_tools(
    tools: Iterable[McpToolInfo],
    allowed_tools: Sequence[str],
    *,
    deny_by_default: bool = True,
) -> list[McpToolInfo]:
    """Filter discovered McpToolInfo items to those permitted by allowed_tools."""
    return [
        tool
        for tool in tools
        if is_tool_allowed(
            tool.name,
            allowed_tools,
            deny_by_default=deny_by_default,
        )
    ]


def assert_tool_allowed(
    config: McpServerConfig,
    tool_name: str,
    *,
    deny_by_default: bool = True,
) -> None:
    """Raise TOOL_POLICY_DENIED if tool_name is not permitted on this MCP server."""
    if not is_tool_allowed(
        tool_name,
        config.allowed_tools,
        deny_by_default=deny_by_default,
    ):
        raise ConnectorError(
            ErrorCode.TOOL_POLICY_DENIED,
            f"MCP tool {tool_name!r} is not in allowlist for server {config.name!r}",
            retryable=False,
            details={"server_id": config.id, "tool": tool_name},
        )


__all__ = ["assert_tool_allowed", "filter_allowed_tools", "is_tool_allowed"]
