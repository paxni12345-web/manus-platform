"""Argument schema and ToolSpec metadata for the python_exec tool.

Callers: packages/tools/python_exec/tool.py, tool registry, and schema utilities.
Constraints: Sandbox subprocess execution (risk=medium, read_only=False).
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "python_exec"
TOOL_DESCRIPTION: Final[str] = (
    "Execute Python code in an isolated sandbox subprocess with cwd set to "
    "/workspace. Captures stdout, stderr, and generated plot images as artifacts."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 120
TOOL_READ_ONLY: Final[bool] = False


class PythonExecArgs(BaseModel):
    """Validated arguments for running Python code inside the sandbox."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(
        min_length=1,
        description="Python source code to execute in the workspace sandbox.",
    )
    timeout_s: int = Field(
        default=60,
        ge=1,
        le=600,
        description="Maximum execution time in seconds (1 to 600).",
    )

    @field_validator("code")
    @classmethod
    def _validate_code(cls, value: str) -> str:
        if "\x00" in value or not value.strip():
            raise ValueError("code must be non-empty and free of null bytes")
        return value


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for python_exec."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=PythonExecArgs.model_json_schema(),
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
    "PythonExecArgs",
    "build_tool_spec",
]
