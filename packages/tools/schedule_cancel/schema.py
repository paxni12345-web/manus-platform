"""Argument schema and ToolSpec for the schedule_cancel tool."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "schedule_cancel"
TOOL_DESCRIPTION: Final[str] = (
    "Pause or delete an existing scheduled task owned by the current user. "
    "Use when the user asks to stop, disable, or remove a scheduled automation. "
    "Only schedules belonging to the current user can be cancelled."
)


class ScheduleCancelArgs(BaseModel):
    """Validated arguments for schedule_cancel."""

    model_config = ConfigDict(extra="forbid")

    schedule_id: str = Field(min_length=1, max_length=64)


TOOL_SPEC: Final[ToolSpec] = ToolSpec(
    name=TOOL_NAME,
    description=TOOL_DESCRIPTION,
    json_schema=ScheduleCancelArgs.model_json_schema(),
    risk=RiskLevel.medium,
    timeout_s=15,
    read_only=False,
)

__all__ = ["TOOL_NAME", "TOOL_SPEC", "ScheduleCancelArgs"]
