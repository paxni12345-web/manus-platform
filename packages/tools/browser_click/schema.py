"""Argument schema and ToolSpec metadata for the browser_click tool.

Callers: packages/tools/browser_click/tool.py, tool registry, and schema utilities.
Constraints: Enforces exclusive target: either element index OR paired (x, y) coords.
"""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "browser_click"
TOOL_DESCRIPTION: Final[str] = (
    "Click an interactive browser element by its snapshot index OR click at "
    "explicit viewport (x, y) pixel coordinates."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 45
TOOL_READ_ONLY: Final[bool] = False


class BrowserClickArgs(BaseModel):
    """Validated arguments for clicking an element or viewport position."""

    model_config = ConfigDict(extra="forbid")

    index: int | None = Field(
        default=None,
        ge=0,
        description="Interactive element index from the latest browser_view snapshot.",
    )
    x: int | None = Field(
        default=None,
        ge=0,
        description="Viewport X coordinate in pixels (must be paired with y).",
    )
    y: int | None = Field(
        default=None,
        ge=0,
        description="Viewport Y coordinate in pixels (must be paired with x).",
    )
    button: Literal["left", "right", "middle"] = Field(
        default="left",
        description="Mouse button to click ('left', 'right', or 'middle').",
    )
    double: bool = Field(
        default=False,
        description="Perform a double-click instead of a single click.",
    )

    @model_validator(mode="after")
    def _validate_target(self) -> BrowserClickArgs:
        if (self.x is None) != (self.y is None):
            raise ValueError("Both x and y coordinates must be provided together")
        has_index = self.index is not None
        has_coords = self.x is not None and self.y is not None
        if has_index == has_coords:
            raise ValueError("Provide either index or (x, y) coordinates, not both")
        return self


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for browser_click."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=BrowserClickArgs.model_json_schema(),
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
    "BrowserClickArgs",
    "build_tool_spec",
]
