"""Argument schema and ToolSpec metadata for the gui_find_element tool."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "gui_find_element"
TOOL_DESCRIPTION: Final[str] = (
    "Find a UI element by description via accessibility tree, OCR, or vision."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = True


class GuiFindElementArgs(BaseModel):
    """Validated arguments for locating a UI element."""

    model_config = ConfigDict(extra="forbid")

    description: str = Field(
        min_length=1,
        max_length=512,
        description="Human-readable description of the target UI element.",
    )


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for gui_find_element."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=GuiFindElementArgs.model_json_schema(),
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
    "GuiFindElementArgs",
    "build_tool_spec",
]
