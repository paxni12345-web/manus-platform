"""Argument schema and ToolSpec metadata for the gui_play_macro tool."""

from __future__ import annotations

from typing import Any, Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "gui_play_macro"
TOOL_DESCRIPTION: Final[str] = (
    "Replay a recorded GUI macro sequence with variable substitution."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 120
TOOL_READ_ONLY: Final[bool] = False


class GuiPlayMacroArgs(BaseModel):
    """Validated arguments for replaying a GUI macro."""

    model_config = ConfigDict(extra="forbid")

    macro_name: str = Field(
        min_length=1,
        max_length=128,
        description="Name of the recorded macro to replay.",
    )
    steps: list[dict[str, Any]] = Field(
        default_factory=list,
        max_length=100,
        description="Optional inline macro steps overriding stored macro steps.",
    )
    variables: dict[str, str] = Field(
        default_factory=dict,
        description="Template variables substituted into step text or target_ref.",
    )


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for gui_play_macro."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=GuiPlayMacroArgs.model_json_schema(),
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
    "GuiPlayMacroArgs",
    "build_tool_spec",
]
