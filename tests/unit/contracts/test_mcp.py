"""Unit tests for MCP server config and tool info contracts.

Target: packages/contracts/mcp.py.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.mcp import McpScope, McpServerConfig, McpToolInfo, McpTransport


def test_mcp_https_enforced_for_http_and_sse() -> None:
    """http and sse transports require https:// URLs."""
    cfg = McpServerConfig(
        id="mcp-1",
        name="Docs MCP",
        transport=McpTransport.http,
        url="https://mcp.example.com/v1",
        scope=McpScope.org,
    )
    assert cfg.url == "https://mcp.example.com/v1"

    with pytest.raises(ValidationError, match="https://"):
        McpServerConfig(
            id="mcp-2",
            name="Insecure",
            transport=McpTransport.sse,
            url="http://mcp.example.com/sse",
        )


def test_mcp_stdio_and_env_refs_reject_secrets() -> None:
    """stdio requires command; env_refs rejects secret values and assignments."""
    stdio_cfg = McpServerConfig(
        id="mcp-stdio",
        name="Local FS",
        transport=McpTransport.stdio,
        command="npx",
        args=["-y", "@modelcontextprotocol/server-filesystem"],
        env_refs=["GITHUB_TOKEN"],
    )
    assert stdio_cfg.env_refs == ["GITHUB_TOKEN"]

    with pytest.raises(ValidationError, match="command"):
        McpServerConfig(
            id="mcp-bad",
            name="Missing cmd",
            transport=McpTransport.stdio,
        )

    for bad_ref in ["API_KEY=secret", "sk-1234567890", "ghp_abcdef", "lowercase_var"]:
        with pytest.raises(ValidationError):
            McpServerConfig(
                id="mcp-bad-env",
                name="Bad Env",
                transport=McpTransport.stdio,
                command="python",
                env_refs=[bad_ref],
            )

    tool = McpToolInfo(
        name="search_docs",
        description="Search docs",
        input_schema={"type": "object"},
    )
    assert tool.name == "search_docs"
