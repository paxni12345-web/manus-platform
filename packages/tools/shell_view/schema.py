"""Argument schema and ToolSpec metadata for the shell_view tool.

Callers: packages/tools/shell_view/tool.py, tool registry, and schema utilities.
Constraints: Read-only tool (read_only=True, risk=low) for inspecting PTY output.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "shell_view"
TOOL_DESCRIPTION: Final[str] = (
    "Inspect recent stdout/stderr output and running status for an active or "
    "finished background shell session."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = True


class ShellViewArgs(BaseModel):
    """Validated arguments for viewing a sandbox shell session's output."""

    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(
        min_length=1,
        description="Identifier of the shell session to inspect.",
    )
    tail_lines: int = Field(
        default=100,
        ge=1,
        le=5000,
        description="Number of trailing output lines to return (1 to 5000).",
    )

    @field_validator("session_id")
    @classmethod
    def _validate_session_id(cls, value: str) -> str:
        if "\x00" in value or not value.strip():
            raise ValueError("session_id must be non-empty and free of null bytes")
        return value


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for shell_view."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=ShellViewArgs.model_json_schema(),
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
    "ShellViewArgs",
    "build_tool_spec",
]
