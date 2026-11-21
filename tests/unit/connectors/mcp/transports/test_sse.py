"""Unit tests for HTTPS SSE MCP transport and SSRF guard enforcement."""

from __future__ import annotations

import httpx
import pytest

from packages.connectors.errors import ConnectorError
from packages.connectors.mcp.transports.sse import SseMcpTransport
from packages.contracts.errors import ErrorCode
from packages.contracts.mcp import McpServerConfig, McpTransport

pytestmark = pytest.mark.unit


def _public_resolver(_host: str, _port: int) -> list[str]:
    return ["93.184.216.34"]


def _sse_config(url: str = "https://mcp.example.com/sse") -> McpServerConfig:
    return McpServerConfig(
        id="srv-sse",
        name="remote-sse",
        transport=McpTransport.sse,
        url=url,
    )


async def test_sse_transport_blocks_ssrf_url() -> None:
    transport = SseMcpTransport(
        _sse_config("https://169.254.169.254/sse"),
        resolve_dns=False,
    )
    with pytest.raises(ConnectorError) as exc_info:
        await transport.connect()
    assert exc_info.value.code == ErrorCode.TOOL_POLICY_DENIED


async def test_sse_transport_discovers_endpoint_and_sends_jsonrpc() -> None:
    def _handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(
                200,
                text="event: endpoint\ndata: /messages?session=abc\n\n",
                headers={"content-type": "text/event-stream"},
            )
        assert str(request.url) == "https://mcp.example.com/messages?session=abc"
        return httpx.Response(
            200,
            text='data: {"jsonrpc":"2.0","id":1,"result":{"ok":true}}\n\n',
            headers={"content-type": "text/event-stream"},
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))
    transport = SseMcpTransport(
        _sse_config(),
        client=client,
        resolver=_public_resolver,
    )
    await transport.connect()
    assert transport.message_url == "https://mcp.example.com/messages?session=abc"

    resp = await transport.send({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert resp["result"] == {"ok": True}
    await transport.close()
    await client.aclose()


async def test_sse_transport_blocks_ssrf_in_discovered_endpoint() -> None:
    def _handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text="event: endpoint\ndata: https://127.0.0.1/messages\n\n",
            headers={"content-type": "text/event-stream"},
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))
    transport = SseMcpTransport(
        _sse_config(),
        client=client,
        resolver=_public_resolver,
    )
    with pytest.raises(ConnectorError) as exc_info:
        await transport.connect()
    assert exc_info.value.code == ErrorCode.TOOL_POLICY_DENIED
    await client.aclose()
