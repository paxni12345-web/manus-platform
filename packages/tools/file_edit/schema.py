"""Argument schema and ToolSpec metadata for the file_edit tool.

Callers: packages/tools/file_edit/tool.py, tool registry, and schema utilities.
Constraints: Enforces workspace-relative path and non-empty search target text.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "file_edit"
TOOL_DESCRIPTION: Final[str] = (
    "Perform an exact search-and-replace edit on an existing workspace file. "
    "Requires a unique match for 'old' unless replace_all=True."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = False


class FileEditArgs(BaseModel):
    """Validated arguments for applying a targeted text edit to a workspace file."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(
        min_length=1,
        description="Workspace-relative POSIX path of the file to edit.",
    )
    old: str = Field(
        min_length=1,
        description="Exact existing text snippet to find and replace.",
    )
    new: str = Field(
        description="Replacement text (may be empty to delete the matched snippet).",
    )
    replace_all: bool = Field(
        default=False,
        description="Replace all occurrences instead of requiring a single match.",
    )

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)

    @field_validator("old", "new")
    @classmethod
    def _validate_no_null_bytes(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("edit text must not contain null bytes")
        return value


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for file_edit."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=FileEditArgs.model_json_schema(),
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
    "FileEditArgs",
    "build_tool_spec",
]
