"""Argument schema and ToolSpec metadata for the file_search tool.

Callers: packages/tools/file_search/tool.py, tool registry, and schema utilities.
Constraints: Read-only (read_only=True, risk=low); workspace-relative scope path.
"""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "file_search"
TOOL_DESCRIPTION: Final[str] = (
    "Search workspace files by filename glob ('glob') or content pattern ('grep'). "
    "Returns up to 200 matching paths or lines with line numbers."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = True


class FileSearchArgs(BaseModel):
    """Validated arguments for searching file names or contents in the workspace."""

    model_config = ConfigDict(extra="forbid")

    pattern: str = Field(
        min_length=1,
        description="Glob pattern (mode='glob') or regex search query (mode='grep').",
    )
    path: str | None = Field(
        default=None,
        description=(
            "Optional workspace-relative subdirectory or file path ('.' for root)."
        ),
    )
    mode: Literal["glob", "grep"] = Field(
        description="Search mode: 'glob' for filenames or 'grep' for file contents.",
    )
    max_results: int = Field(
        default=200,
        ge=1,
        le=200,
        description="Maximum number of matching results to return (1 to 200).",
    )
    case_sensitive: bool = Field(
        default=True,
        description="Whether pattern matching is case-sensitive.",
    )

    @field_validator("pattern")
    @classmethod
    def _validate_pattern(cls, value: str) -> str:
        if "\x00" in value or not value.strip():
            raise ValueError("pattern must be non-empty and free of null bytes")
        return value

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str | None) -> str | None:
        if value is None or value == ".":
            return value
        return validate_workspace_relative_path(value)


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for file_search."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=FileSearchArgs.model_json_schema(),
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
    "FileSearchArgs",
    "build_tool_spec",
]
