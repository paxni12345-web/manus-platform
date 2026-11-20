"""Argument schema and ToolSpec metadata for the shell_write_stdin tool.

Callers: packages/tools/shell_write_stdin/tool.py, registry, and schema utilities.
Constraints: Interactive PTY input (risk=medium, read_only=False); blocks null bytes.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "shell_write_stdin"
TOOL_DESCRIPTION: Final[str] = (
    "Write text input to the standard input (PTY) of a running interactive "
    "shell session, optionally pressing Enter."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = False


class ShellWriteStdinArgs(BaseModel):
    """Validated arguments for writing stdin to an interactive shell session."""

    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(
        min_length=1,
        description="Identifier of the running interactive shell session.",
    )
    text: str = Field(
        description="Input text to write to the session stdin (may be empty).",
    )
    press_enter: bool = Field(
        default=True,
        description="Append a newline after writing text to simulate pressing Enter.",
    )

    @field_validator("session_id")
    @classmethod
    def _validate_session_id(cls, value: str) -> str:
        if "\x00" in value or not value.strip():
            raise ValueError("session_id must be non-empty and free of null bytes")
        return value

    @field_validator("text")
    @classmethod
    def _validate_text(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("stdin text must not contain null bytes")
        return value


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for shell_write_stdin."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=ShellWriteStdinArgs.model_json_schema(),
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
    "ShellWriteStdinArgs",
    "build_tool_spec",
]
