"""Argument schema and ToolSpec for `browser_drag`."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, model_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "browser_drag"
TOOL_DESCRIPTION: Final[str] = (
    "Drag an element (`from_index`) and drop it onto another element (`to_index`) "
    "using indices from the latest `browser_view` snapshot. Use for kanban cards, "
    "sliders, or sortable lists; do not use for file uploads."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 45
TOOL_READ_ONLY: Final[bool] = False


class BrowserDragArgs(BaseModel):
    """Arguments for dragging one element onto another."""

    model_config = ConfigDict(extra="forbid")

    from_index: int = Field(ge=0, description="Source element index.")
    to_index: int = Field(ge=0, description="Target drop element index.")

    @model_validator(mode="after")
    def _distinct(self) -> BrowserDragArgs:
        if self.from_index == self.to_index:
            raise ValueError("from_index and to_index must be different")
        return self


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for browser_drag."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=BrowserDragArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=TOOL_READ_ONLY,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()
