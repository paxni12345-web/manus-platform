"""Argument schema and ToolSpec metadata for the browser_scroll tool.

Callers: packages/tools/browser_scroll/tool.py, tool registry, and schema utilities.
Constraints: Scroll direction restricted to up/down/left/right; positive amount.
"""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "browser_scroll"
TOOL_DESCRIPTION: Final[str] = (
    "Scroll the browser viewport or a specific scrollable element in a given "
    "direction and report updated scroll offsets."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = False


class BrowserScrollArgs(BaseModel):
    """Validated arguments for scrolling the sandbox browser page or an element."""

    model_config = ConfigDict(extra="forbid")

    direction: Literal["up", "down", "left", "right"] = Field(
        description="Direction to scroll ('up', 'down', 'left', or 'right').",
    )
    amount: int = Field(
        default=500,
        ge=1,
        le=10_000,
        description="Scroll distance in pixels (1 to 10,000).",
    )
    index: int | None = Field(
        default=None,
        ge=0,
        description="Optional scrollable element index from browser_view.",
    )


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for browser_scroll."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=BrowserScrollArgs.model_json_schema(),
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
    "BrowserScrollArgs",
    "build_tool_spec",
]
