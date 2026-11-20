"""Argument schema and ToolSpec metadata for the expose_port tool.

Callers: packages/tools/expose_port/tool.py, tool registry, and schema utilities.
Constraints: Port bounded to [1, 65535] (risk=medium, read_only=False).
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "expose_port"
TOOL_DESCRIPTION: Final[str] = (
    "Expose a listening TCP port from the sandbox via a signed temporary preview "
    "URL after verifying a service is actively listening on that port."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = False


class ExposePortArgs(BaseModel):
    """Validated arguments for exposing a listening sandbox TCP port."""

    model_config = ConfigDict(extra="forbid")

    port: int = Field(
        ge=1,
        le=65535,
        description="Listening TCP port number inside the sandbox (1 to 65535).",
    )
    label: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
        description="Optional human-readable label for the exposed preview URL.",
    )

    @field_validator("label")
    @classmethod
    def _validate_label(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if "\x00" in value or not value.strip():
            raise ValueError("label must be non-empty and free of null bytes")
        return value.strip()


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for expose_port."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=ExposePortArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=TOOL_READ_ONLY,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = [
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "ExposePortArgs",
    "build_tool_spec",
]
