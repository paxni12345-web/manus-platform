"""Argument schema and ToolSpec metadata for the file_list tool.

Callers: packages/tools/file_list/tool.py, tool registry, and schema utilities.
Constraints: Read-only (read_only=True, risk=low); workspace-relative directory path.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "file_list"
TOOL_DESCRIPTION: Final[str] = (
    "List files and subdirectories in the workspace as a tree with sizes and "
    "timestamps, capped at 500 entries."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = True


class FileListArgs(BaseModel):
    """Validated arguments for listing files under a workspace directory."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(
        default=".",
        description="Workspace-relative directory to list ('.' for workspace root).",
    )
    depth: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Maximum directory recursion depth (1 to 10).",
    )
    include_hidden: bool = Field(
        default=False,
        description="Include dotfiles and hidden directories in the listing.",
    )

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        if value == ".":
            return value
        return validate_workspace_relative_path(value)


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for file_list."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=FileListArgs.model_json_schema(),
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
    "FileListArgs",
    "build_tool_spec",
]
