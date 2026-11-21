"""Sandboxed stdio MCP transport using SandboxToolServerPort.

Callers: McpClient, McpManager, and transports factory.
Constraints: Never spawns subprocesses on worker host; executes only via sandbox port.
"""

from __future__ import annotations

import json
import shlex
from typing import Any, Protocol, runtime_checkable

from packages.connectors.errors import ConnectorError
from packages.contracts.errors import ErrorCode
from packages.contracts.mcp import McpServerConfig, McpTransport
from packages.contracts.sandbox import ExecRequest, ExecResult


@runtime_checkable
class SandboxToolServerPort(Protocol):
    """Dependency-inversion port for executing commands inside an isolated sandbox."""

    async def exec(self, request: ExecRequest) -> ExecResult:
        """Execute a command inside the task sandbox and return its result."""


class StdioMcpTransport:
    """MCP JSON-RPC 2.0 transport executing stdio servers inside a sandbox."""

    def __init__(
        self,
        config: McpServerConfig,
        *,
        sandbox: SandboxToolServerPort,
        env: dict[str, str] | None = None,
        timeout_s: int = 30,
        cwd: str = "/workspace",
    ) -> None:
        if config.transport != McpTransport.stdio:
            raise ConnectorError(
                ErrorCode.MCP_INVALID_CONFIG,
                f"Expected stdio transport, got {config.transport.value!r}",
            )
        if not config.command or not config.command.strip():
            raise ConnectorError(
                ErrorCode.MCP_INVALID_CONFIG,
                "stdio MCP server requires a non-empty command",
            )
        self._config = config
        self._sandbox = sandbox
        self._env = dict(env or {})
        self._timeout_s = timeout_s
        self._cwd = cwd
        self._connected = False
        self._session_id: str | None = None

    @property
    def connected(self) -> bool:
        """Return whether the transport session is active."""
        return self._connected

    async def connect(self) -> None:
        """Mark the sandboxed stdio transport ready for JSON-RPC calls."""
        self._connected = True

    async def send(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Send a JSON-RPC request to the sandboxed MCP server and parse response."""
        if not self._connected:
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"stdio MCP transport for {self._config.name!r} is not connected",
                retryable=True,
            )

        line = json.dumps(payload, separators=(",", ":"))
        cmd_parts = [self._config.command or "", *self._config.args]
        server_cmd = " ".join(shlex.quote(part) for part in cmd_parts if part)
        wrapped_cmd = f"printf '%s\\n' {shlex.quote(line)} | {server_cmd}"

        req = ExecRequest(
            command=wrapped_cmd,
            cwd=self._cwd,
            timeout_s=self._timeout_s,
            env=dict(self._env),
            session_id=self._session_id,
        )
        try:
            result = await self._sandbox.exec(req)
        except Exception as exc:
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"Sandbox execution failed for MCP server {self._config.name!r}",
                retryable=True,
                details={"server_id": self._config.id},
            ) from exc

        if result.session_id:
            self._session_id = result.session_id

        if result.timed_out or result.exit_code != 0:
            raise ConnectorError(
                ErrorCode.MCP_SERVER_UNREACHABLE,
                f"MCP stdio server {self._config.name!r} failed "
                f"(exit_code={result.exit_code}, timed_out={result.timed_out})",
                retryable=True,
                details={
                    "server_id": self._config.id,
                    "exit_code": result.exit_code,
                    "timed_out": result.timed_out,
                },
            )

        return _parse_jsonrpc_stdout(result.stdout, server_name=self._config.name)

    async def close(self) -> None:
        """Close the transport session."""
        self._connected = False
        self._session_id = None


def _parse_jsonrpc_stdout(stdout: str, *, server_name: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in stdout.splitlines() if ln.strip()]
    for line in reversed(lines):
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed
    raise ConnectorError(
        ErrorCode.MCP_SERVER_UNREACHABLE,
        f"Invalid JSON-RPC response from stdio MCP server {server_name!r}",
        retryable=False,
    )


__all__ = ["SandboxToolServerPort", "StdioMcpTransport"]
