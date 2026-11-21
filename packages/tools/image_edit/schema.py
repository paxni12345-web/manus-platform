"""Argument schema and ToolSpec metadata for the image_edit tool.

Callers: packages/tools/image_edit/tool.py and tool registry.
Constraints: Validates source path, edit instruction, and optional mask path.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "image_edit"
TOOL_DESCRIPTION: Final[str] = (
    "Edit, inpaint, or remove the background of an existing workspace image.\n"
    "Use when modifying an existing PNG/JPEG image with an edit instruction.\n"
    "Do not use to create an image from scratch; use image_generate instead.\n"
    "Caveat: Never overwrites the original file; writes a new edited file."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 120


class ImageEditArgs(BaseModel):
    """Validated arguments for the image_edit tool."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(
        min_length=1,
        description="Workspace-relative POSIX path to the source image.",
    )
    instruction: str = Field(
        min_length=1,
        max_length=2000,
        description="Edit instruction (e.g. 'remove background', 'add sunset').",
    )
    mask: str | None = Field(
        default=None,
        description="Optional workspace-relative path to a mask PNG.",
    )
    output_path: str | None = Field(
        default=None,
        description="Optional output path (defaults to <stem>_edited.<ext>).",
    )

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)

    @field_validator("mask", "output_path")
    @classmethod
    def _validate_optional_path(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_workspace_relative_path(value)


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for image_edit."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=ImageEditArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=False,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = ["TOOL_NAME", "TOOL_RISK", "TOOL_SPEC", "ImageEditArgs"]
