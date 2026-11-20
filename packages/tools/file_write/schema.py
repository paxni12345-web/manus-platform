"""Argument schema and ToolSpec metadata for the file_write tool.

Callers: packages/tools/file_write/tool.py, tool registry, and schema utilities.
Constraints: Enforces workspace-relative path and 5 MiB per-write content cap.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "file_write"
TOOL_DESCRIPTION: Final[str] = (
    "Create or overwrite a file in the workspace sandbox atomically, creating "
    "parent directories if needed. Set append=True to append instead."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = False
MAX_WRITE_BYTES: Final[int] = 5 * 1024 * 1024


class FileWriteArgs(BaseModel):
    """Validated arguments for writing or appending to a workspace file."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(
        min_length=1,
        description="Workspace-relative POSIX path of the file to write.",
    )
    content: str = Field(
        description="UTF-8 text content to write to the file (max 5 MiB).",
    )
    append: bool = Field(
        default=False,
        description="Append content to an existing file instead of overwriting it.",
    )

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)

    @field_validator("content")
    @classmethod
    def _validate_content_size(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("file content must not contain null bytes")
        if len(value.encode("utf-8")) > MAX_WRITE_BYTES:
            raise ValueError(f"content exceeds maximum size of {MAX_WRITE_BYTES} bytes")
        return value


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for file_write."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=FileWriteArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=TOOL_READ_ONLY,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = [
    "MAX_WRITE_BYTES",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "FileWriteArgs",
    "build_tool_spec",
]
