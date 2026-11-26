"""Argument schema and ToolSpec metadata for the gui_drag tool."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "gui_drag"
TOOL_DESCRIPTION: Final[str] = (
    "Drag and drop from (from_x, from_y) to (to_x, to_y) in the GUI."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 45
TOOL_READ_ONLY: Final[bool] = False


class GuiDragArgs(BaseModel):
    """Validated arguments for dragging between two screen coordinates."""

    model_config = ConfigDict(extra="forbid")

    from_x: int = Field(ge=0, le=7680, description="Starting X coordinate in pixels.")
    from_y: int = Field(ge=0, le=4320, description="Starting Y coordinate in pixels.")
    to_x: int = Field(ge=0, le=7680, description="Target X coordinate in pixels.")
    to_y: int = Field(ge=0, le=4320, description="Target Y coordinate in pixels.")


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for gui_drag."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=GuiDragArgs.model_json_schema(),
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
    "GuiDragArgs",
    "build_tool_spec",
]
