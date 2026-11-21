"""Argument schema and ToolSpec metadata for the file_convert tool.

Callers: packages/tools/file_convert/tool.py and tool registry.
Constraints: Validates workspace-relative source path and target format.
"""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "file_convert"
TOOL_DESCRIPTION: Final[str] = (
    "Convert a workspace file to another format (pdf, docx, md, html, png, csv).\n"
    "Use when transforming existing files via LibreOffice, pandoc, or ImageMagick.\n"
    "Do not use to author new documents from scratch; use docx_create or pdf_create.\n"
    "Caveat: Unsupported format pairs or conversions exceeding timeout fail cleanly."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 90


class FileConvertArgs(BaseModel):
    """Validated arguments for the file_convert tool."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(
        min_length=1,
        description="Workspace-relative POSIX path to the source file.",
    )
    to: Literal["pdf", "docx", "md", "html", "png", "csv"] = Field(
        description="Target file extension/format.",
    )

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for file_convert."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=FileConvertArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=False,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = ["TOOL_NAME", "TOOL_RISK", "TOOL_SPEC", "FileConvertArgs"]
