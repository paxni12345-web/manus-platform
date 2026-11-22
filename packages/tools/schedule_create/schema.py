"""Argument schema and ToolSpec for the schedule_create tool."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.schedule import ScheduleKind
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "schedule_create"
TOOL_DESCRIPTION: Final[str] = (
    "Create a recurring or one-time scheduled task (cron, interval, or once). "
    "Use when the user asks to automate a task on a schedule; do not use for "
    "one-off immediate tasks. Requires user approval before activating."
)


class ScheduleCreateArgs(BaseModel):
    """Validated arguments for schedule_create."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    prompt: str = Field(min_length=1, max_length=50_000)
    kind: ScheduleKind
    expr: str = Field(min_length=1, max_length=128)
    timezone: str = "UTC"


TOOL_SPEC: Final[ToolSpec] = ToolSpec(
    name=TOOL_NAME,
    description=TOOL_DESCRIPTION,
    json_schema=ScheduleCreateArgs.model_json_schema(),
    risk=RiskLevel.high,
    timeout_s=15,
    read_only=False,
)

__all__ = ["TOOL_NAME", "TOOL_SPEC", "ScheduleCreateArgs"]
