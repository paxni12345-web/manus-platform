"""Unit tests for HTTPS MCP transport and SSRF guard enforcement."""

from __future__ import annotations

import httpx
import pytest

from packages.connectors.errors import ConnectorError
from packages.connectors.mcp.transports.http import HttpMcpTransport
from packages.contracts.errors import ErrorCode
from packages.contracts.mcp import McpServerConfig, McpTransport

pytestmark = pytest.mark.unit


def _public_resolver(_host: str, _port: int) -> list[str]:
    return ["93.184.216.34"]


def _http_config(url: str = "https://mcp.example.com/rpc") -> McpServerConfig:
    return McpServerConfig(
        id="srv-http",
        name="remote-http",
        transport=McpTransport.http,
        url=url,
    )


@pytest.mark.parametrize(
    "blocked_url",
    [
        "https://127.0.0.1/mcp",
        "https://localhost/mcp",
        "https://169.254.169.254/latest/meta-data",
        "https://10.0.0.1/mcp",
        "https://192.168.1.10/mcp",
        "https://metadata.google.internal/mcp",
    ],
)
async def test_http_transport_blocks_ssrf_targets(blocked_url: str) -> None:
    transport = HttpMcpTransport(_http_config(blocked_url), resolve_dns=False)
    with pytest.raises(ConnectorError) as exc_info:
        await transport.connect()
    assert exc_info.value.code == ErrorCode.TOOL_POLICY_DENIED


async def test_http_transport_blocks_dns_rebinding_to_private_ip() -> None:
    def _private_dns(_host: str, _port: int) -> list[str]:
        return ["10.20.30.40"]

    transport = HttpMcpTransport(_http_config(), resolver=_private_dns)
    with pytest.raises(ConnectorError) as exc_info:
        await transport.connect()
    assert exc_info.value.code == ErrorCode.TOOL_POLICY_DENIED


async def test_http_transport_sends_jsonrpc_over_https() -> None:
    def _handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.headers["Authorization"] == "Bearer tok-123"
        return httpx.Response(
            200,
            json={"jsonrpc": "2.0", "id": 1, "result": {"tools": []}},
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))
    transport = HttpMcpTransport(
        _http_config(),
        client=client,
        headers={"Authorization": "Bearer tok-123"},
        resolver=_public_resolver,
    )
    await transport.connect()
    resp = await transport.send({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert resp["result"] == {"tools": []}
    await transport.close()
    await client.aclose()


async def test_http_transport_blocks_redirects() -> None:
    def _handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "https://127.0.0.1/secret"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))
    transport = HttpMcpTransport(
        _http_config(),
        client=client,
        resolver=_public_resolver,
    )
    await transport.connect()
    with pytest.raises(ConnectorError) as exc_info:
        await transport.send({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert exc_info.value.code == ErrorCode.TOOL_POLICY_DENIED
    await client.aclose()


async def test_http_transport_maps_5xx_to_retryable_unreachable() -> None:
    def _handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="unavailable")

    client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))
    transport = HttpMcpTransport(
        _http_config(),
        client=client,
        resolver=_public_resolver,
    )
    await transport.connect()
    with pytest.raises(ConnectorError) as exc_info:
        await transport.send({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert exc_info.value.code == ErrorCode.MCP_SERVER_UNREACHABLE
    assert exc_info.value.retryable is True
    await client.aclose()
