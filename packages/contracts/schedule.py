"""Scheduled tasks, event triggers, and idempotent job run contracts.

Callers: packages/scheduler, db schedule/trigger/job_run repos, API routers.
Constraints: timezone must be valid IANA; malformed 5-field cron is rejected.
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Final, Literal
from zoneinfo import available_timezones

from pydantic import BaseModel, Field, field_validator, model_validator

from packages.contracts.common import JsonDict, TaskId, UlidStr, UtcDateTime

_VALID_TIMEZONES: Final[frozenset[str]] = frozenset(available_timezones())
_CRON_FIELD_RE: Final[re.Pattern[str]] = re.compile(
    r"^(\*|[0-9]+(-[0-9]+)?)(/[0-9]+)?(,(\*|[0-9]+(-[0-9]+)?)(/[0-9]+)?)*$"
)
_INTERVAL_RE: Final[re.Pattern[str]] = re.compile(r"^[1-9]\d*[smhd]?$")


class ScheduleKind(StrEnum):
    """Recurrence strategy for a scheduled task."""

    cron = "cron"
    interval = "interval"
    once = "once"


class MisfirePolicy(StrEnum):
    """Behavior when a scheduled run is missed due to downtime or overlap."""

    skip = "skip"
    run_once = "run_once"
    catch_up = "catch_up"


class TriggerType(StrEnum):
    """Event source type for reactive task triggers."""

    webhook = "webhook"
    email = "email"
    connector_event = "connector_event"


class JobRunStatus(StrEnum):
    """Execution outcome of a fired schedule run."""

    pending = "pending"
    running = "running"
    done = "done"
    failed = "failed"
    skipped = "skipped"


def _validate_cron_expr(expr: str) -> str:
    """Validate a standard 5-field cron expression."""
    parts = expr.strip().split()
    if len(parts) != 5:
        raise ValueError(f"Cron expression must have 5 fields, got {len(parts)}")
    for part in parts:
        if not _CRON_FIELD_RE.fullmatch(part):
            raise ValueError(f"Malformed cron field: {part!r}")
    return " ".join(parts)


class Schedule(BaseModel):
    """Recurring or one-time autonomous task schedule."""

    id: UlidStr
    owner_type: Literal["user", "org"] = "user"
    owner_id: UlidStr
    prompt: str | None = None
    template_id: str | None = None
    kind: ScheduleKind
    expr: str = Field(min_length=1, max_length=128)
    timezone: str = "UTC"
    misfire_policy: MisfirePolicy = MisfirePolicy.skip
    max_concurrent: int = Field(default=1, ge=1, le=10)
    enabled: bool = True

    @field_validator("timezone")
    @classmethod
    def _validate_timezone(cls, value: str) -> str:
        if value not in _VALID_TIMEZONES:
            raise ValueError(f"Unknown IANA timezone: {value!r}")
        return value

    @model_validator(mode="after")
    def _validate_schedule_fields(self) -> Schedule:
        has_prompt = bool(self.prompt and self.prompt.strip())
        if not has_prompt and not self.template_id:
            raise ValueError("Schedule requires either prompt or template_id")
        if self.kind == ScheduleKind.cron:
            _validate_cron_expr(self.expr)
        elif self.kind == ScheduleKind.interval:
            if not _INTERVAL_RE.fullmatch(self.expr.strip()):
                raise ValueError(f"Invalid interval expression: {self.expr!r}")
        return self


class Trigger(BaseModel):
    """Event-driven trigger that launches a task from webhooks or connectors."""

    id: UlidStr
    owner_type: Literal["user", "org"] = "user"
    owner_id: UlidStr
    type: TriggerType
    filter: JsonDict = Field(default_factory=dict)
    prompt_template: str = Field(min_length=1)
    enabled: bool = True


class JobRun(BaseModel):
    """Idempotent execution record for a single schedule firing."""

    id: UlidStr
    schedule_id: UlidStr
    task_id: TaskId | None = None
    fired_at: UtcDateTime
    status: JobRunStatus = JobRunStatus.pending
    error: str | None = None


__all__ = [
    "JobRun",
    "JobRunStatus",
    "MisfirePolicy",
    "Schedule",
    "ScheduleKind",
    "Trigger",
    "TriggerType",
]
