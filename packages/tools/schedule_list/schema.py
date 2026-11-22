"""Argument schema and ToolSpec for the schedule_list tool."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "schedule_list"
TOOL_DESCRIPTION: Final[str] = (
    "List the current user's scheduled tasks, including enabled status and "
    "next run times. Use to inspect existing automations before creating or "
    "cancelling schedules."
)


class ScheduleListArgs(BaseModel):
    """Validated arguments for schedule_list."""

    model_config = ConfigDict(extra="forbid")

    include_disabled: bool = False


TOOL_SPEC: Final[ToolSpec] = ToolSpec(
    name=TOOL_NAME,
    description=TOOL_DESCRIPTION,
    json_schema=ScheduleListArgs.model_json_schema(),
    risk=RiskLevel.low,
    timeout_s=15,
    read_only=True,
)

__all__ = ["TOOL_NAME", "TOOL_SPEC", "ScheduleListArgs"]
