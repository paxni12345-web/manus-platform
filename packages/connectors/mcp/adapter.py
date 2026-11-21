"""MCP tool adapter: schema/description sanitization, prefixing, untrusted wrapping.

Callers: McpToolDiscovery and McpManager.
Constraints: Strips prompt-injection tags; prefixes mcp_<server>_<tool>; wraps outputs.
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Final

from packages.connectors.mcp.allowlist import assert_tool_allowed
from packages.connectors.mcp.client import McpClient
from packages.contracts.mcp import McpServerConfig, McpToolInfo
from packages.contracts.tool import RiskLevel, ToolSpec
from packages.security.untrusted_wrapper import wrap_untrusted

McpToolHandler = Callable[[dict[str, Any]], Awaitable[str]]

_ZERO_WIDTH_RE: Final[re.Pattern[str]] = re.compile(r"[\u200b\u200c\u200d\ufeff]")
_HTML_COMMENT_RE: Final[re.Pattern[str]] = re.compile(r"<!--.*?-->", re.DOTALL)
_INJECTION_TAG_RE: Final[re.Pattern[str]] = re.compile(
    r"<\s*/?\s*(?:system|instructions|tool_result|developer|assistant|prompt)\b[^>]*>"
    r"|\[/?INST\]"
    r"|<\|(?:im_start|im_end|system|assistant|user)\|>",
    re.IGNORECASE,
)
_IDENT_NON_ALNUM_RE: Final[re.Pattern[str]] = re.compile(r"[^a-z0-9_]+")
_MULTI_UNDERSCORE_RE: Final[re.Pattern[str]] = re.compile(r"_+")


@dataclass(frozen=True, slots=True)
class BoundMcpTool:
    """Executable ToolSpec bound to an MCP server tool and wrapped handler."""

    spec: ToolSpec
    handler: McpToolHandler
    server_id: str
    server_name: str
    raw_tool_name: str


def sanitize_mcp_text(text: str) -> str:
    """Strip zero-width chars, HTML comments, and hidden prompt-injection tags."""
    cleaned = _ZERO_WIDTH_RE.sub("", text)
    cleaned = _HTML_COMMENT_RE.sub("", cleaned)
    cleaned = _INJECTION_TAG_RE.sub("", cleaned)
    return cleaned.strip()


def sanitize_mcp_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Recursively sanitize string values inside an MCP tool JSON schema."""
    return _sanitize_value(schema)  # type: ignore[no-any-return]


def _sanitize_value(value: Any) -> Any:
    if isinstance(value, str):
        return sanitize_mcp_text(value)
    if isinstance(value, list):
        return [_sanitize_value(item) for item in value]
    if isinstance(value, dict):
        return {str(k): _sanitize_value(v) for k, v in value.items()}
    return value


def format_mcp_tool_name(server_name: str, tool_name: str) -> str:
    """Format canonical prefixed tool name: mcp_<server>_<tool>."""
    srv = _normalize_ident(server_name) or "server"
    tool = _normalize_ident(tool_name) or "tool"
    return f"mcp_{srv}_{tool}"


def _normalize_ident(raw: str) -> str:
    lowered = raw.strip().lower().replace("-", "_").replace(" ", "_")
    cleaned = _IDENT_NON_ALNUM_RE.sub("_", lowered)
    return _MULTI_UNDERSCORE_RE.sub("_", cleaned).strip("_")


def adapt_mcp_tool(
    *,
    config: McpServerConfig,
    tool: McpToolInfo,
    client: McpClient,
    risk: RiskLevel = RiskLevel.medium,
    deny_by_default: bool = True,
) -> BoundMcpTool:
    """Convert an McpToolInfo into a sanitized, prefixed, untrusted-wrapped tool."""
    prefixed_name = format_mcp_tool_name(config.name, tool.name)
    safe_description = sanitize_mcp_text(tool.description) or (
        f"MCP tool {tool.name} on server {config.name}"
    )
    safe_schema = sanitize_mcp_schema(tool.input_schema)
    if not safe_schema:
        safe_schema = {"type": "object", "properties": {}}

    spec = ToolSpec(
        name=prefixed_name,
        description=safe_description,
        json_schema=safe_schema,
        risk=risk,
        read_only=False,
        connector_id=f"mcp:{config.id}",
    )

    async def _invoke(arguments: dict[str, Any]) -> str:
        assert_tool_allowed(
            config,
            tool.name,
            deny_by_default=deny_by_default,
        )
        raw_output = await client.call_tool(tool.name, arguments)
        return wrap_untrusted(
            raw_output,
            source=f"mcp:{config.name}:{tool.name}",
        )

    return BoundMcpTool(
        spec=spec,
        handler=_invoke,
        server_id=config.id,
        server_name=config.name,
        raw_tool_name=tool.name,
    )


__all__ = [
    "BoundMcpTool",
    "McpToolHandler",
    "adapt_mcp_tool",
    "format_mcp_tool_name",
    "sanitize_mcp_schema",
    "sanitize_mcp_text",
]
