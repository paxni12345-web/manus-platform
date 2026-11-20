"""Argument schema and ToolSpec metadata for the shell_kill tool.

Callers: packages/tools/shell_kill/tool.py, tool registry, and schema utilities.
Constraints: Mutating process control (read_only=False, risk=low) with signal enum.
"""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "shell_kill"
TOOL_DESCRIPTION: Final[str] = (
    "Terminate a background shell session by sending a POSIX signal to its "
    "process group (SIGTERM followed by SIGKILL escalation if needed)."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 15
TOOL_READ_ONLY: Final[bool] = False


class ShellKillArgs(BaseModel):
    """Validated arguments for terminating a sandbox shell session."""

    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(
        min_length=1,
        description="Identifier of the background shell session to terminate.",
    )
    signal: Literal["SIGTERM", "SIGKILL", "SIGINT", "SIGHUP"] = Field(
        default="SIGTERM",
        description="POSIX signal to send to the session process group.",
    )

    @field_validator("session_id")
    @classmethod
    def _validate_session_id(cls, value: str) -> str:
        if "\x00" in value or not value.strip():
            raise ValueError("session_id must be non-empty and free of null bytes")
        return value


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for shell_kill."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=ShellKillArgs.model_json_schema(),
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
    "ShellKillArgs",
    "build_tool_spec",
]
