"""Unit tests for McpClient JSON-RPC 2.0 handshake, discovery, and tool calls."""

from __future__ import annotations

from typing import Any

import pytest

from packages.connectors.errors import ConnectorError
from packages.connectors.mcp.client import McpClient
from packages.contracts.errors import ErrorCode

pytestmark = pytest.mark.unit


class FakeTransport:
    """In-memory McpTransportBase recording sent JSON-RPC payloads."""

    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self._responses = list(responses)
        self.sent: list[dict[str, Any]] = []
        self._connected = False

    @property
    def connected(self) -> bool:
        return self._connected

    async def connect(self) -> None:
        self._connected = True

    async def send(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.sent.append(payload)
        return self._responses.pop(0)

    async def close(self) -> None:
        self._connected = False


async def test_client_initialize_list_tools_with_pagination_and_call() -> None:
    transport = FakeTransport(
        [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "result": {"capabilities": {"tools": {}}},
            },
            {
                "jsonrpc": "2.0",
                "id": 2,
                "result": {
                    "tools": [
                        {
                            "name": "read_file",
                            "description": "Read a file",
                            "inputSchema": {"type": "object", "properties": {}},
                        }
                    ],
                    "nextCursor": "page-2",
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 3,
                "result": {
                    "tools": [{"name": "list_dir", "description": "List dir"}],
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 4,
                "result": {"content": [{"type": "text", "text": "hello world"}]},
            },
        ]
    )

    async with McpClient(transport, server_name="fs") as client:
        assert client.initialized is True
        assert client.server_capabilities == {"tools": {}}
        tools = await client.list_tools()
        assert [t.name for t in tools] == ["read_file", "list_dir"]
        output = await client.call_tool("read_file", {"path": "/workspace/a.txt"})
        assert output == "hello world"

    assert transport.connected is False


async def test_client_raises_on_jsonrpc_error_and_is_error() -> None:
    transport = FakeTransport(
        [
            {"jsonrpc": "2.0", "id": 1, "result": {}},
            {
                "jsonrpc": "2.0",
                "id": 2,
                "error": {"code": -32601, "message": "Method not found"},
            },
            {
                "jsonrpc": "2.0",
                "id": 3,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": "permission denied"}],
                },
            },
        ]
    )

    client = McpClient(transport, server_name="srv")
    await client.connect()
    with pytest.raises(ConnectorError) as exc1:
        await client.list_tools()
    assert exc1.value.code == ErrorCode.MCP_SERVER_UNREACHABLE

    with pytest.raises(ConnectorError) as exc2:
        await client.call_tool("secret_tool", {})
    assert exc2.value.code == ErrorCode.MCP_SERVER_UNREACHABLE
    assert "permission denied" in exc2.value.message


async def test_client_requires_initialize_before_calls() -> None:
    client = McpClient(FakeTransport([]), server_name="srv")
    with pytest.raises(ConnectorError) as exc_info:
        await client.list_tools()
    assert exc_info.value.code == ErrorCode.MCP_SERVER_UNREACHABLE
