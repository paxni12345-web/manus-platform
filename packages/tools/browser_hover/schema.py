"""Argument schema and ToolSpec for `browser_hover`."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "browser_hover"
TOOL_DESCRIPTION: Final[str] = (
    "Move the mouse cursor over an interactive element by snapshot index to reveal "
    "hover menus or tooltips. Use when a menu only opens on hover; do not use when "
    "a click is required (use `browser_click`). Run `browser_view` afterward if "
    "newly revealed elements need to be inspected."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = False


class BrowserHoverArgs(BaseModel):
    """Arguments for hovering over an element by snapshot index."""

    model_config = ConfigDict(extra="forbid")

    index: int = Field(ge=0, description="Snapshot element index to hover over.")


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for browser_hover."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=BrowserHoverArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=TOOL_READ_ONLY,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()
