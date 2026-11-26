"""Argument schema and ToolSpec metadata for the gui_read_screen tool."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "gui_read_screen"
TOOL_DESCRIPTION: Final[str] = (
    "Read redacted OCR and accessibility text from the active GUI screen."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = True


class GuiReadScreenArgs(BaseModel):
    """Validated arguments for reading text from the active GUI screen."""

    model_config = ConfigDict(extra="forbid")

    max_chars: int = Field(
        default=8000,
        ge=100,
        le=16384,
        description="Maximum number of characters to return from the screen text.",
    )


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for gui_read_screen."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=GuiReadScreenArgs.model_json_schema(),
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
    "GuiReadScreenArgs",
    "build_tool_spec",
]
