"""Argument schema and ToolSpec metadata for the image_generate tool.

Callers: packages/tools/image_generate/tool.py and tool registry.
Constraints: Enforces n <= 4 and workspace-relative output prefix/path.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "image_generate"
TOOL_DESCRIPTION: Final[str] = (
    "Generate up to 4 images from a text prompt using server-side image providers.\n"
    "Use when creating illustrations, UI mockups, or hero visuals for documents.\n"
    "Do not use for charts/diagrams with exact numbers; use chart_create instead.\n"
    "Caveat: Prompts are safety-moderated and per-task image generation budget applies."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 120


class ImageGenerateArgs(BaseModel):
    """Validated arguments for the image_generate tool."""

    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=1, max_length=2000, description="Image prompt.")
    size: str = Field(default="1024x1024", description="Target image dimensions.")
    n: int = Field(default=1, ge=1, le=4, description="Number of images (1..4).")
    style: str | None = Field(default=None, description="Optional visual style.")
    path: str = Field(
        default="generated/image.png",
        description="Workspace-relative output path.",
    )

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for image_generate."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=ImageGenerateArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=False,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = ["TOOL_NAME", "TOOL_RISK", "TOOL_SPEC", "ImageGenerateArgs"]
