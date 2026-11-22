"""Integration test: MCP stdio transport runs strictly inside sandbox port."""

from __future__ import annotations

import json

import pytest

from packages.connectors.mcp.transports.stdio import StdioMcpTransport
from packages.contracts.mcp import McpServerConfig, McpTransport
from packages.contracts.sandbox import ExecRequest, ExecResult


class _FakeSandboxToolServer:
    def __init__(self) -> None:
        self.commands: list[str] = []

    async def exec(self, request: ExecRequest) -> ExecResult:
        self.commands.append(request.command)
        resp = json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"ok": True}})
        return ExecResult(exit_code=0, stdout=resp, stderr="", duration_ms=5)


@pytest.mark.integration
async def test_mcp_stdio_executes_via_sandbox_port_only() -> None:
    sbx = _FakeSandboxToolServer()
    cfg = McpServerConfig(
        id="fs",
        name="Filesystem",
        transport=McpTransport.stdio,
        command="npx",
        args=["-y", "@modelcontextprotocol/server-filesystem"],
    )
    transport = StdioMcpTransport(config=cfg, sandbox=sbx)
    await transport.connect()
    resp = await transport.send({"jsonrpc": "2.0", "id": 1, "method": "ping"})
    assert resp["result"] == {"ok": True}
    assert len(sbx.commands) == 1
    await transport.close()
