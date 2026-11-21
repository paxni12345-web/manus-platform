"""Unit tests for per-server MCP tool allowlist enforcement."""

from __future__ import annotations

import pytest

from packages.connectors.errors import ConnectorError
from packages.connectors.mcp.allowlist import (
    assert_tool_allowed,
    filter_allowed_tools,
    is_tool_allowed,
)
from packages.contracts.errors import ErrorCode
from packages.contracts.mcp import McpServerConfig, McpToolInfo, McpTransport

pytestmark = pytest.mark.unit


def test_is_tool_allowed_exact_glob_and_empty_deny_by_default() -> None:
    assert is_tool_allowed("read_file", ["read_file", "list_*"]) is True
    assert is_tool_allowed("list_dir", ["read_file", "list_*"]) is True
    assert is_tool_allowed("write_file", ["read_file", "list_*"]) is False
    assert is_tool_allowed("read_file", []) is False
    assert is_tool_allowed("read_file", [], deny_by_default=False) is True
    assert is_tool_allowed("", ["*"]) is False


def test_filter_allowed_tools_filters_tool_list() -> None:
    tools = [
        McpToolInfo(name="read_file"),
        McpToolInfo(name="write_file"),
        McpToolInfo(name="read_dir"),
    ]
    filtered = filter_allowed_tools(tools, ["read_*"])
    assert [t.name for t in filtered] == ["read_file", "read_dir"]


def test_assert_tool_allowed_raises_policy_denied() -> None:
    cfg = McpServerConfig(
        id="srv-1",
        name="fs",
        transport=McpTransport.stdio,
        command="npx",
        allowed_tools=["read_file"],
    )
    assert_tool_allowed(cfg, "read_file")
    with pytest.raises(ConnectorError) as exc_info:
        assert_tool_allowed(cfg, "exec_shell")
    assert exc_info.value.code == ErrorCode.TOOL_POLICY_DENIED
