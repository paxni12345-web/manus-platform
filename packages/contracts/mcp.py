"""MCP server configuration and discovered tool metadata contracts.

Callers: connectors/mcp client, db mcp_repo, API mcp router, and UI settings.
Constraints: http/sse URLs must use https://; env_refs must hold key names only.
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Final

from pydantic import BaseModel, Field, field_validator, model_validator

from packages.contracts.common import JsonDict

_ENV_KEY_RE: Final[re.Pattern[str]] = re.compile(r"^[A-Z][A-Z0-9_]{0,127}$")
_SECRET_PREFIXES: Final[tuple[str, ...]] = (
    "sk-",
    "ghp_",
    "gho_",
    "xoxb-",
    "xoxp-",
    "bearer ",
    "aiza",
    "akia",
)


class McpTransport(StrEnum):
    """Supported Model Context Protocol transport modes."""

    stdio = "stdio"
    http = "http"
    sse = "sse"


class McpScope(StrEnum):
    """Ownership scope of an MCP server configuration."""

    user = "user"
    org = "org"


class McpServerConfig(BaseModel):
    """Validated MCP server connection and tool allowlist configuration."""

    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    transport: McpTransport
    command: str | None = None
    args: list[str] = Field(default_factory=list)
    url: str | None = None
    env_refs: list[str] = Field(default_factory=list)
    allowed_tools: list[str] = Field(default_factory=list)
    scope: McpScope = McpScope.user
    enabled: bool = True

    @field_validator("env_refs")
    @classmethod
    def _validate_env_refs(cls, refs: list[str]) -> list[str]:
        for ref in refs:
            lowered = ref.lower()
            if "=" in ref or any(lowered.startswith(p) for p in _SECRET_PREFIXES):
                raise ValueError(
                    f"env_refs must contain secret key names only, not values: {ref!r}"
                )
            if not _ENV_KEY_RE.fullmatch(ref):
                raise ValueError(
                    f"env_refs entry must be uppercase env var name: {ref!r}"
                )
        return refs

    @model_validator(mode="after")
    def _validate_transport_fields(self) -> McpServerConfig:
        if self.transport == McpTransport.stdio:
            if not self.command or not self.command.strip():
                raise ValueError("stdio MCP server requires a non-empty command")
        else:
            if not self.url or not self.url.startswith("https://"):
                raise ValueError(
                    f"{self.transport.value} MCP server url must use https://"
                )
        return self


class McpToolInfo(BaseModel):
    """Tool metadata discovered from an MCP server."""

    name: str = Field(min_length=1)
    description: str = ""
    input_schema: JsonDict = Field(default_factory=dict)


__all__ = [
    "McpScope",
    "McpServerConfig",
    "McpToolInfo",
    "McpTransport",
]
