"""Schedule CRUD service with plan quota, OrgPolicy, and cron validation.

Callers: API schedules router, schedule_* tools (via ToolContext DI), and tests.
Constraints: Enforces per-plan quotas, prompt bounds, and OrgPolicy restrictions.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import OrgPolicy
from packages.contracts.schedule import MisfirePolicy, Schedule, ScheduleKind
from packages.scheduler.cron import next_runs
from packages.scheduler.quotas import enforce_schedule_quota


class ScheduleService:
    """Manages Schedule lifecycle, quota enforcement, and OrgPolicy validation."""

    def __init__(self) -> None:
        self._schedules: dict[str, Schedule] = {}
        self._next_run_at: dict[str, datetime | None] = {}

    def create(
        self,
        *,
        owner_id: str,
        owner_type: Literal["user", "org"] = "user",
        prompt: str | None = None,
        template_id: str | None = None,
        kind: ScheduleKind,
        expr: str,
        timezone: str = "UTC",
        misfire_policy: MisfirePolicy = MisfirePolicy.skip,
        max_concurrent: int = 1,
        plan_id: str = "free",
        org_policy: OrgPolicy | None = None,
        required_tools: list[str] | None = None,
        after: datetime | None = None,
    ) -> Schedule:
        """Validate quotas, policy, and cron/timezone, then store a new Schedule."""
        if prompt is not None and len(prompt) > 50_000:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Schedule prompt exceeds 50,000 chars"
            )
        if org_policy is not None and required_tools:
            for tool_name in required_tools:
                if not org_policy.is_tool_allowed(tool_name):
                    raise AppError(
                        ErrorCode.ORG_PERMISSION_DENIED,
                        f"OrgPolicy forbids tool {tool_name!r} in scheduled task",
                    )

        current_count = sum(
            1 for s in self._schedules.values() if s.owner_id == owner_id
        )
        enforce_schedule_quota(
            plan_id=plan_id, current_count=current_count, kind=kind, expr=expr
        )
        runs = next_runs(kind=kind, expr=expr, timezone=timezone, after=after, count=1)
        sched = Schedule(
            id=new_ulid(),
            owner_type=owner_type,
            owner_id=owner_id,
            prompt=prompt,
            template_id=template_id,
            kind=kind,
            expr=expr,
            timezone=timezone,
            misfire_policy=misfire_policy,
            max_concurrent=max_concurrent,
            enabled=True,
        )
        self._schedules[sched.id] = sched
        self._next_run_at[sched.id] = runs[0] if runs else None
        return sched

    def get(self, schedule_id: str, *, owner_id: str) -> Schedule:
        """Return schedule owned by owner_id or raise AppError(NOT_FOUND_TASK)."""
        sched = self._schedules.get(schedule_id)
        if sched is None or sched.owner_id != owner_id:
            raise AppError(
                ErrorCode.NOT_FOUND_TASK,
                f"Schedule {schedule_id!r} not found",
            )
        return sched

    def list_for_owner(
        self, owner_id: str, *, include_disabled: bool = False
    ) -> list[Schedule]:
        """List schedules belonging to owner_id."""
        return [
            s
            for s in self._schedules.values()
            if s.owner_id == owner_id and (include_disabled or s.enabled)
        ]

    def next_run_for(self, schedule_id: str) -> datetime | None:
        """Return computed next_run_at timestamp for schedule_id."""
        return self._next_run_at.get(schedule_id)

    def pause(self, schedule_id: str, *, owner_id: str) -> Schedule:
        """Disable a schedule so it stops firing."""
        sched = self.get(schedule_id, owner_id=owner_id)
        updated = sched.model_copy(update={"enabled": False})
        self._schedules[schedule_id] = updated
        return updated

    def resume(
        self, schedule_id: str, *, owner_id: str, after: datetime | None = None
    ) -> Schedule:
        """Re-enable a paused schedule and recompute next_run_at."""
        sched = self.get(schedule_id, owner_id=owner_id)
        runs = next_runs(
            kind=sched.kind,
            expr=sched.expr,
            timezone=sched.timezone,
            after=after,
            count=1,
        )
        updated = sched.model_copy(update={"enabled": True})
        self._schedules[schedule_id] = updated
        self._next_run_at[schedule_id] = runs[0] if runs else None
        return updated

    def delete(self, schedule_id: str, *, owner_id: str) -> None:
        """Delete a schedule owned by owner_id."""
        self.get(schedule_id, owner_id=owner_id)
        self._schedules.pop(schedule_id, None)
        self._next_run_at.pop(schedule_id, None)


__all__ = ["ScheduleService"]
