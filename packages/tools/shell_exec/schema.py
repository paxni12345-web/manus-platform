"""Argument schema and ToolSpec metadata for the shell_exec tool.

Callers: packages/tools/shell_exec/tool.py, tool registry, and schema utilities.
Constraints: Workspace-relative cwd when set; timeout_s bounded to [1, 600].
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "shell_exec"
TOOL_DESCRIPTION: Final[str] = (
    "Execute a bash shell command inside the isolated workspace sandbox. "
    "Set background=True for long-running servers or processes and inspect "
    "output later with shell_view."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 120
TOOL_READ_ONLY: Final[bool] = False


class ShellExecArgs(BaseModel):
    """Validated arguments for executing a shell command in the sandbox."""

    model_config = ConfigDict(extra="forbid")

    command: str = Field(
        min_length=1,
        description="Shell command to execute inside the workspace sandbox.",
    )
    cwd: str | None = Field(
        default=None,
        description=(
            "Optional workspace-relative working directory ('.' for workspace root)."
        ),
    )
    timeout_s: int = Field(
        default=60,
        ge=1,
        le=600,
        description="Maximum execution time in seconds (1 to 600).",
    )
    background: bool = Field(
        default=False,
        description="Run in the background and return a session_id immediately.",
    )
    session_id: str | None = Field(
        default=None,
        min_length=1,
        description="Optional existing shell session identifier to reuse.",
    )

    @field_validator("command")
    @classmethod
    def _validate_command(cls, value: str) -> str:
        if "\x00" in value or not value.strip():
            raise ValueError("command must be non-empty and free of null bytes")
        return value

    @field_validator("cwd")
    @classmethod
    def _validate_cwd(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if value == ".":
            return value
        return validate_workspace_relative_path(value)

    @field_validator("session_id")
    @classmethod
    def _validate_session_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if "\x00" in value or not value.strip():
            raise ValueError("session_id must be non-empty and free of null bytes")
        return value


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for shell_exec."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=ShellExecArgs.model_json_schema(),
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
    "ShellExecArgs",
    "build_tool_spec",
]
