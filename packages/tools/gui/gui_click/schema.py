"""Argument schema and ToolSpec metadata for the gui_click tool."""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "gui_click"
TOOL_DESCRIPTION: Final[str] = (
    "Click, double-click, or right-click a UI element by target_ref or (x, y)."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = False


class GuiClickArgs(BaseModel):
    """Validated arguments for clicking a GUI element or coordinate."""

    model_config = ConfigDict(extra="forbid")

    target_ref: str | None = Field(
        default=None,
        min_length=1,
        max_length=128,
        description="Element reference returned by gui_find_element.",
    )
    x: int | None = Field(
        default=None,
        ge=0,
        le=7680,
        description="Screen X coordinate in pixels (must be paired with y).",
    )
    y: int | None = Field(
        default=None,
        ge=0,
        le=4320,
        description="Screen Y coordinate in pixels (must be paired with x).",
    )
    button: Literal["left", "right"] = Field(
        default="left",
        description="Mouse button to click ('left' or 'right').",
    )
    double: bool = Field(
        default=False,
        description="Perform a double-click instead of a single click.",
    )

    @model_validator(mode="after")
    def _validate_target(self) -> GuiClickArgs:
        if (self.x is None) != (self.y is None):
            raise ValueError("Both x and y coordinates must be provided together")
        has_ref = self.target_ref is not None
        has_coords = self.x is not None and self.y is not None
        if has_ref == has_coords:
            raise ValueError(
                "Provide either target_ref or (x, y) coordinates, not both"
            )
        if self.double and self.button == "right":
            raise ValueError("Double-click is only supported with the left button")
        return self


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for gui_click."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=GuiClickArgs.model_json_schema(),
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
    "GuiClickArgs",
    "build_tool_spec",
]
