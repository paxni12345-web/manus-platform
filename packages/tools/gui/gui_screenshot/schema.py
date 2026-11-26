"""Argument schema and ToolSpec metadata for the gui_screenshot tool."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "gui_screenshot"
TOOL_DESCRIPTION: Final[str] = (
    "Capture the current GUI desktop or mobile screen with sensitive regions masked."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = True


class GuiScreenshotArgs(BaseModel):
    """Validated arguments for capturing a masked GUI screenshot."""

    model_config = ConfigDict(extra="forbid")

    mask_sensitive: bool = Field(
        default=True,
        description="Mask detected sensitive regions before returning.",
    )
    include_ocr: bool = Field(
        default=True,
        description="Include redacted OCR text extracted from the captured screen.",
    )


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for gui_screenshot."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=GuiScreenshotArgs.model_json_schema(),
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
    "GuiScreenshotArgs",
    "build_tool_spec",
]
