"""Argument schema and ToolSpec metadata for the gui_scroll tool."""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "gui_scroll"
TOOL_DESCRIPTION: Final[str] = (
    "Scroll the GUI viewport or window in a specified direction and amount."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = False


class GuiScrollArgs(BaseModel):
    """Validated arguments for scrolling the GUI screen."""

    model_config = ConfigDict(extra="forbid")

    direction: Literal["up", "down", "left", "right"] = Field(
        default="down",
        description="Scroll direction ('up', 'down', 'left', or 'right').",
    )
    amount: int = Field(
        default=3,
        ge=1,
        le=10000,
        description="Scroll steps or pixel delta.",
    )
    x: int | None = Field(
        default=None,
        ge=0,
        le=7680,
        description="Optional X coordinate where scrolling occurs.",
    )
    y: int | None = Field(
        default=None,
        ge=0,
        le=4320,
        description="Optional Y coordinate where scrolling occurs.",
    )

    @model_validator(mode="after")
    def _validate_coords(self) -> GuiScrollArgs:
        if (self.x is None) != (self.y is None):
            raise ValueError("Both x and y coordinates must be provided together")
        return self


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for gui_scroll."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=GuiScrollArgs.model_json_schema(),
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
    "GuiScrollArgs",
    "build_tool_spec",
]
