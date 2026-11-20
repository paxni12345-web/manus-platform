"""Argument schema and ToolSpec metadata for the file_read tool.

Callers: packages/tools/file_read/tool.py, tool registry, and schema utilities.
Constraints: Read-only (read_only=True, risk=low); strictly workspace-relative path.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "file_read"
TOOL_DESCRIPTION: Final[str] = (
    "Read a file inside the workspace sandbox by relative path. Supports line "
    "ranges for text/code files and automatic extraction for PDF/DOCX/XLSX/images."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = True


class FileReadArgs(BaseModel):
    """Validated arguments for reading a workspace-relative file."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(
        min_length=1,
        description="Workspace-relative POSIX path to the target file.",
    )
    start_line: int | None = Field(
        default=None,
        ge=1,
        description="Optional 1-based inclusive starting line number.",
    )
    end_line: int | None = Field(
        default=None,
        ge=1,
        description="Optional 1-based inclusive ending line number.",
    )
    max_bytes: int = Field(
        default=65_536,
        ge=1,
        le=5_242_880,
        description="Maximum bytes to read before truncating (1 to 5,242,880).",
    )

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)

    @model_validator(mode="after")
    def _validate_line_range(self) -> FileReadArgs:
        if (
            self.start_line is not None
            and self.end_line is not None
            and self.end_line < self.start_line
        ):
            raise ValueError("end_line must be greater than or equal to start_line")
        return self


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for file_read."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=FileReadArgs.model_json_schema(),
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
    "FileReadArgs",
    "build_tool_spec",
]
