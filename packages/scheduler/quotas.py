"""Per-plan schedule count and minimum interval frequency quotas.

Callers: ScheduleService and unit tests.
Constraints: Raises AppError(SCHEDULE_QUOTA_EXCEEDED) on quota/frequency violations.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.schedule import ScheduleKind
from packages.scheduler.cron import parse_cron_fields, parse_interval_seconds


@dataclass(frozen=True, slots=True)
class ScheduleQuota:
    """Plan-level limits on schedule count and minimum firing interval."""

    max_schedules: int
    min_interval_seconds: int


PLAN_SCHEDULE_QUOTAS: Final[dict[str, ScheduleQuota]] = {
    "free": ScheduleQuota(max_schedules=5, min_interval_seconds=300),
    "pro": ScheduleQuota(max_schedules=50, min_interval_seconds=60),
    "team": ScheduleQuota(max_schedules=200, min_interval_seconds=60),
}


def estimate_min_interval_seconds(kind: ScheduleKind, expr: str) -> int | None:
    """Estimate minimum interval in seconds for interval/cron expressions."""
    if kind == ScheduleKind.interval:
        return parse_interval_seconds(expr)
    if kind == ScheduleKind.cron:
        mins, hrs, *_ = parse_cron_fields(expr)
        if len(mins) == 60:
            return 60
        sorted_mins = sorted(mins)
        if len(sorted_mins) > 1:
            return (
                min(b - a for a, b in zip(sorted_mins, sorted_mins[1:], strict=False))
                * 60
            )
        if len(hrs) > 1:
            sorted_hrs = sorted(hrs)
            return (
                min(b - a for a, b in zip(sorted_hrs, sorted_hrs[1:], strict=False))
                * 3600
            )
        return 86400
    return None


def enforce_schedule_quota(
    *,
    plan_id: str,
    current_count: int,
    kind: ScheduleKind,
    expr: str,
) -> None:
    """Validate schedule count and minimum frequency against plan quota."""
    quota = PLAN_SCHEDULE_QUOTAS.get(plan_id, PLAN_SCHEDULE_QUOTAS["free"])
    if current_count >= quota.max_schedules:
        raise AppError(
            ErrorCode.SCHEDULE_QUOTA_EXCEEDED,
            f"Schedule limit ({quota.max_schedules}) reached for plan {plan_id}",
        )
    interval_s = estimate_min_interval_seconds(kind, expr)
    if interval_s is not None and interval_s < quota.min_interval_seconds:
        raise AppError(
            ErrorCode.SCHEDULE_QUOTA_EXCEEDED,
            f"Interval {interval_s}s is below minimum {quota.min_interval_seconds}s",
        )


__all__ = [
    "PLAN_SCHEDULE_QUOTAS",
    "ScheduleQuota",
    "enforce_schedule_quota",
    "estimate_min_interval_seconds",
]
