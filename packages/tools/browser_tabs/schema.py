"""Argument schema and ToolSpec for `browser_tabs`."""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "browser_tabs"
TOOL_DESCRIPTION: Final[str] = (
    "Manage open browser tabs: list all tabs, switch to a tab by index, "
    "close a tab, or open a new tab (capped at 8 tabs max). "
    "Use when juggling multiple pages; do not use for navigating the active tab "
    "(use browser_navigate instead). Raises an error if tab limit 8 is exceeded."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = False


class BrowserTabsArgs(BaseModel):
    """Arguments for listing, switching, closing, or opening browser tabs."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["list", "switch", "close", "new"]
    index: int | None = Field(
        default=None, ge=0, description="Target tab index for switch/close."
    )
    url: str | None = Field(default=None, description="Optional URL for new tab.")

    @model_validator(mode="after")
    def _validate_action(self) -> BrowserTabsArgs:
        if self.action in ("switch", "close") and self.index is None:
            raise ValueError(f"index is required when action={self.action!r}")
        return self


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for browser_tabs."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=BrowserTabsArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=TOOL_READ_ONLY,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()
