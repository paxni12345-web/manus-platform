"""Argument schema and ToolSpec metadata for the gui_wait_for tool."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, model_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "gui_wait_for"
TOOL_DESCRIPTION: Final[str] = (
    "Wait until specified text or a UI element appears on screen or timeout expires."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 120
TOOL_READ_ONLY: Final[bool] = True


class GuiWaitForArgs(BaseModel):
    """Validated arguments for waiting on GUI text or element appearance."""

    model_config = ConfigDict(extra="forbid")

    text: str | None = Field(
        default=None,
        min_length=1,
        max_length=512,
        description="Substring to wait for in the screen OCR/a11y text.",
    )
    element_description: str | None = Field(
        default=None,
        min_length=1,
        max_length=512,
        description="Element description to wait for via find_element.",
    )
    timeout_s: float = Field(
        default=10.0,
        gt=0.0,
        le=120.0,
        description="Maximum wait duration in seconds.",
    )
    poll_interval_s: float = Field(
        default=0.5,
        ge=0.01,
        le=10.0,
        description="Polling interval in seconds between checks.",
    )

    @model_validator(mode="after")
    def _validate_target(self) -> GuiWaitForArgs:
        if self.text is None and self.element_description is None:
            raise ValueError("Provide text, element_description, or both")
        return self


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for gui_wait_for."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=GuiWaitForArgs.model_json_schema(),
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
    "GuiWaitForArgs",
    "build_tool_spec",
]
