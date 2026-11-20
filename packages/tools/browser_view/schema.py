"""Argument schema and ToolSpec metadata for the browser_view tool.

Callers: packages/tools/browser_view/tool.py, tool registry, and schema utilities.
Constraints: Read-only (read_only=True, risk=low) browser viewport/DOM snapshot.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "browser_view"
TOOL_DESCRIPTION: Final[str] = (
    "Capture the current browser viewport screenshot and indexed list of "
    "interactive DOM elements for use with browser_click and browser_type."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = True


class BrowserViewArgs(BaseModel):
    """Validated arguments for inspecting the active sandbox browser page."""

    model_config = ConfigDict(extra="forbid")

    include_screenshot: bool = Field(
        default=True,
        description="Include a compressed viewport screenshot in the observation.",
    )
    max_elements: int = Field(
        default=100,
        ge=1,
        le=500,
        description="Maximum number of interactive DOM elements to index (1 to 500).",
    )


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for browser_view."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=BrowserViewArgs.model_json_schema(),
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
    "BrowserViewArgs",
    "build_tool_spec",
]
