"""Model Context Protocol (MCP) connector package.

Callers: Worker tool assembly, API MCP router, and connector tests.
Constraints: Stdio runs strictly in sandbox; HTTP/SSE enforce SSRF guard.
"""

from __future__ import annotations

from packages.connectors.mcp.adapter import (
    BoundMcpTool,
    McpToolHandler,
    adapt_mcp_tool,
    format_mcp_tool_name,
    sanitize_mcp_schema,
    sanitize_mcp_text,
)
from packages.connectors.mcp.allowlist import (
    assert_tool_allowed,
    filter_allowed_tools,
    is_tool_allowed,
)
from packages.connectors.mcp.client import McpClient
from packages.connectors.mcp.discovery import McpToolDiscovery
from packages.connectors.mcp.health import (
    McpHealthMonitor,
    McpHealthStatus,
    compute_tool_hash,
    compute_toolset_hashes,
)
from packages.connectors.mcp.manager import McpManager, TransportFactory
from packages.connectors.mcp.secrets import McpSecretResolver, redact_env
from packages.connectors.mcp.transports import (
    HttpMcpTransport,
    McpTransportBase,
    SandboxToolServerPort,
    SseMcpTransport,
    StdioMcpTransport,
    create_transport,
)

__all__ = [
    "BoundMcpTool",
    "HttpMcpTransport",
    "McpClient",
    "McpHealthMonitor",
    "McpHealthStatus",
    "McpManager",
    "McpSecretResolver",
    "McpToolDiscovery",
    "McpToolHandler",
    "McpTransportBase",
    "SandboxToolServerPort",
    "SseMcpTransport",
    "StdioMcpTransport",
    "TransportFactory",
    "adapt_mcp_tool",
    "assert_tool_allowed",
    "compute_tool_hash",
    "compute_toolset_hashes",
    "create_transport",
    "filter_allowed_tools",
    "format_mcp_tool_name",
    "is_tool_allowed",
    "redact_env",
    "sanitize_mcp_schema",
    "sanitize_mcp_text",
]
