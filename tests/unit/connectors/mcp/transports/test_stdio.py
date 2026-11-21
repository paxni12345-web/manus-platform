"""Unit tests for sandboxed stdio MCP transport."""

from __future__ import annotations

import json
from typing import Any

import pytest

from packages.connectors.errors import ConnectorError
from packages.connectors.mcp.transports.stdio import (
    SandboxToolServerPort,
    StdioMcpTransport,
)
from packages.contracts.errors import ErrorCode
from packages.contracts.mcp import McpServerConfig, McpTransport
from packages.contracts.sandbox import ExecRequest, ExecResult

pytestmark = pytest.mark.unit


class FakeSandboxPort:
    """In-memory SandboxToolServerPort recording executed requests."""

    def __init__(self, responses: list[ExecResult] | None = None) -> None:
        self.requests: list[ExecRequest] = []
        self._responses = list(responses or [])

    async def exec(self, request: ExecRequest) -> ExecResult:
        self.requests.append(request)
        if self._responses:
            return self._responses.pop(0)
        return ExecResult(
            exit_code=0,
            stdout=json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"ok": True}}),
            session_id="sess-1",
        )


def _stdio_config(**overrides: Any) -> McpServerConfig:
    base: dict[str, Any] = {
        "id": "srv-1",
        "name": "fs-server",
        "transport": McpTransport.stdio,
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-filesystem", "/workspace"],
    }
    base.update(overrides)
    return McpServerConfig(**base)


async def test_stdio_transport_executes_via_sandbox_port() -> None:
    sandbox = FakeSandboxPort()
    assert isinstance(sandbox, SandboxToolServerPort)
    transport = StdioMcpTransport(
        _stdio_config(),
        sandbox=sandbox,
        env={"API_KEY": "secret-val"},
    )
    await transport.connect()
    assert transport.connected is True

    resp = await transport.send({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert resp["result"] == {"ok": True}
    assert len(sandbox.requests) == 1
    req = sandbox.requests[0]
    assert "npx" in req.command
    assert req.env == {"API_KEY": "secret-val"}

    await transport.close()
    assert transport.connected is False


async def test_stdio_transport_rejects_non_stdio_config() -> None:
    cfg = McpServerConfig(
        id="srv-http",
        name="remote",
        transport=McpTransport.http,
        url="https://example.com/mcp",
    )
    with pytest.raises(ConnectorError) as exc_info:
        StdioMcpTransport(cfg, sandbox=FakeSandboxPort())
    assert exc_info.value.code == ErrorCode.MCP_INVALID_CONFIG


async def test_stdio_transport_requires_connect_before_send() -> None:
    transport = StdioMcpTransport(_stdio_config(), sandbox=FakeSandboxPort())
    with pytest.raises(ConnectorError) as exc_info:
        await transport.send({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert exc_info.value.code == ErrorCode.MCP_SERVER_UNREACHABLE


async def test_stdio_transport_raises_on_nonzero_exit_or_timeout() -> None:
    sandbox = FakeSandboxPort([ExecResult(exit_code=1, stderr="boom", timed_out=False)])
    transport = StdioMcpTransport(_stdio_config(), sandbox=sandbox)
    await transport.connect()
    with pytest.raises(ConnectorError) as exc_info:
        await transport.send({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert exc_info.value.code == ErrorCode.MCP_SERVER_UNREACHABLE
    assert exc_info.value.retryable is True


async def test_stdio_transport_parses_last_json_line() -> None:
    stdout = 'banner log line\n{"jsonrpc":"2.0","id":2,"result":{"tools":[]}}\n'
    sandbox = FakeSandboxPort([ExecResult(exit_code=0, stdout=stdout)])
    transport = StdioMcpTransport(_stdio_config(), sandbox=sandbox)
    await transport.connect()
    resp = await transport.send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert resp["result"] == {"tools": []}


async def test_stdio_transport_raises_on_invalid_json_stdout() -> None:
    sandbox = FakeSandboxPort([ExecResult(exit_code=0, stdout="not-json")])
    transport = StdioMcpTransport(_stdio_config(), sandbox=sandbox)
    await transport.connect()
    with pytest.raises(ConnectorError) as exc_info:
        await transport.send({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert exc_info.value.code == ErrorCode.MCP_SERVER_UNREACHABLE
