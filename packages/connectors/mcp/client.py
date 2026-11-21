"""Async MCP JSON-RPC 2.0 client over pluggable transports.

Callers: McpToolDiscovery, McpHealthMonitor, and McpManager.
Constraints: Performs initialize handshake; maps JSON-RPC errors to ConnectorError.
"""

from __future__ import annotations

import itertools
import json
from typing import Any

from packages.connectors.errors import ConnectorError
from packages.connectors.mcp.transports import McpTransportBase
from packages.contracts.errors import ErrorCode
from packages.contracts.mcp import McpToolInfo

_MCP_PROTOCOL_VERSION = "2024-11-05"


class McpClient:
    """High-level Model Context Protocol client using JSON-RPC 2.0."""

    def __init__(
        self,
        transport: McpTransportBase,
        *,
        server_name: str = "mcp",
        client_name: str = "manus-platform",
        client_version: str = "0.1.0",
    ) -> None:
        self._transport = transport
        self._server_name = server_name
        self._client_name = client_name
        self._client_version = client_version
        self._id_counter = itertools.count(1)
        self._initialized = False
        self._server_capabilities: dict[str, Any] = {}

    @property
    def initialized(self) -> bool:
        """Return whether the MCP initialize handshake has completed."""
        return self._initialized

    @property
    def server_capabilities(self) -> dict[str, Any]:
        """Return server capabilities advertised during initialize."""
        return dict(self._server_capabilities)

    async def __aenter__(self) -> McpClient:
        await self.connect()
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()

    async def connect(self) -> dict[str, Any]:
        """Connect transport and execute MCP initialize handshake."""
        await self._transport.connect()
        result = await self._request(
            "initialize",
            {
                "protocolVersion": _MCP_PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {
                    "name": self._client_name,
                    "version": self._client_version,
                },
            },
        )
        caps = result.get("capabilities")
        self._server_capabilities = dict(caps) if isinstance(caps, dict) else {}
        self._initialized = True
        return result

    async def list_tools(self) -> list[McpToolInfo]:
        """Discover all tools exposed by the MCP server, following cursors."""
        self._ensure_initialized()
        tools: list[McpToolInfo] = []
        cursor: str | None = None

        while True:
            params: dict[str, Any] = {}
            if cursor is not None:
                params["cursor"] = cursor
            result = await self._request("tools/list", params or None)
            raw_tools = result.get("tools", [])
            if not isinstance(raw_tools, list):
                raise ConnectorError(
                    ErrorCode.MCP_SERVER_UNREACHABLE,
                    f"Malformed tools/list response from {self._server_name!r}",
                )
            for item in raw_tools:
                if not isinstance(item, dict):
                    continue
                name = str(item.get("name", "")).strip()
                if not name:
                    continue
                desc = str(item.get("description") or "")
                schema = item.get("inputSchema")
                input_schema = (
                    dict(schema)
                    if isinstance(schema, dict)
                    else {"type": "object", "properties": {}}
                )
                tools.append(
                    McpToolInfo(
                        name=name,
                        description=desc,
                        input_schema=input_schema,
                    )
                )
            next_cursor = result.get("nextCursor")
            if not isinstance(next_cursor, str) or not next_cursor:
                break
            cursor = next_cursor

        return tools

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
    ) -> str:
        """Invoke a named MCP tool and return its serialized text output."""
        self._ensure_initialized()
        result = await self._request(
            "tools/call",
            {
                "name": name,
                "arguments": dict(arguments or {}),
            },
        )
        if result.get("isError") is True:
            msg = _extract_content_text(result) or f"MCP tool {name!r} failed"
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                msg,
                retryable=False,
                details={"tool": name, "server": self._server_name},
            )
        return _extract_content_text(result)

    async def close(self) -> None:
        """Close the underlying transport."""
        self._initialized = False
        await self._transport.close()

    def _ensure_initialized(self) -> None:
        if not self._initialized:
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"MCP client for {self._server_name!r} is not initialized",
                retryable=True,
            )

    async def _request(
        self,
        method: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        req_id = next(self._id_counter)
        payload: dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": method,
        }
        if params is not None:
            payload["params"] = params

        response = await self._transport.send(payload)
        if "error" in response and response["error"] is not None:
            err = response["error"]
            err_msg = (
                str(err.get("message", "Unknown MCP error"))
                if isinstance(err, dict)
                else str(err)
            )
            err_code = err.get("code") if isinstance(err, dict) else None
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"MCP {method} error from {self._server_name!r}: {err_msg}",
                retryable=False,
                details={"rpc_code": err_code, "method": method},
            )

        result = response.get("result")
        if result is None:
            return {}
        if not isinstance(result, dict):
            return {"value": result}
        return result


def _extract_content_text(result: dict[str, Any]) -> str:
    content = result.get("content")
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict):
                if "text" in block:
                    parts.append(str(block["text"]))
                else:
                    parts.append(json.dumps(block, sort_keys=True, default=str))
            else:
                parts.append(str(block))
        return "\n".join(parts)
    if content is not None:
        return str(content)
    return json.dumps(result, sort_keys=True, default=str)


__all__ = ["McpClient"]
