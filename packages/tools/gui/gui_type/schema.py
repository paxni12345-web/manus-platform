"""Argument schema and ToolSpec metadata for the gui_type tool."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, model_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "gui_type"
TOOL_DESCRIPTION: Final[str] = (
    "Type text (including Thai/Unicode via IME) or press key combinations in the GUI."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = False


class GuiTypeArgs(BaseModel):
    """Validated arguments for typing text or pressing shortcut keys."""

    model_config = ConfigDict(extra="forbid")

    text: str | None = Field(
        default=None,
        max_length=4096,
        description="Text to type into the active or targeted GUI control.",
    )
    keys: list[str] = Field(
        default_factory=list,
        max_length=16,
        description="Key sequence or chord to press (e.g. ['Control_L', 's']).",
    )
    target_ref: str | None = Field(
        default=None,
        min_length=1,
        max_length=128,
        description="Optional element reference to focus before typing.",
    )

    @model_validator(mode="after")
    def _validate_input(self) -> GuiTypeArgs:
        if self.text is None and not self.keys:
            raise ValueError("Provide text, keys, or both")
        return self


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for gui_type."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=GuiTypeArgs.model_json_schema(),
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
    "GuiTypeArgs",
    "build_tool_spec",
]
