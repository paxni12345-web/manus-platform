"""Argument schema and ToolSpec for `browser_screenshot_full`."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "browser_screenshot_full"
TOOL_DESCRIPTION: Final[str] = (
    "Capture a full-page or CSS-selector screenshot and save it to `/workspace`. "
    "Use when visual inspection of long pages or specific widgets is needed; "
    "for interactive DOM elements use `browser_view`. Output size is bounded "
    "to prevent oversized artifacts."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 45
TOOL_READ_ONLY: Final[bool] = True


class BrowserScreenshotFullArgs(BaseModel):
    """Arguments for capturing a full-page or selector screenshot."""

    model_config = ConfigDict(extra="forbid")

    save_path: str = Field(
        default="screenshot_full.png",
        min_length=1,
        description="Workspace-relative output PNG path.",
    )
    selector: str | None = Field(default=None, description="Optional CSS selector.")


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for browser_screenshot_full."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=BrowserScreenshotFullArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=TOOL_READ_ONLY,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()
