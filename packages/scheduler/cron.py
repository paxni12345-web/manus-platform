"""5-field cron, interval, and once schedule parser with IANA timezone & DST.

Callers: ScheduleService, MisfireHandler, Runner, and schedule_create tool.
Constraints: Rejects malformed cron/interval/once; handles DST spring/fall folds.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Final
from zoneinfo import ZoneInfo, available_timezones

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.schedule import ScheduleKind

_VALID_TZS: Final[frozenset[str]] = frozenset(available_timezones())
_INTERVAL_RE: Final[re.Pattern[str]] = re.compile(r"^([1-9]\d*)([smhd]?)$")
_FIELD_BOUNDS: Final[tuple[tuple[int, int], ...]] = (
    (0, 59),  # minute
    (0, 23),  # hour
    (1, 31),  # day of month
    (1, 12),  # month
    (0, 6),  # day of week (0=Sun..6=Sat; 7 normalized to 0)
)


def _parse_cron_field(
    token: str, min_v: int, max_v: int, *, is_dow: bool = False
) -> frozenset[int]:
    values: set[int] = set()
    for part in token.split(","):
        if "/" in part:
            base, step_str = part.split("/", 1)
            step = int(step_str)
            if step <= 0:
                raise ValueError(f"Step must be > 0 in {token!r}")
        else:
            base, step = part, 1

        if base == "*":
            lo, hi = min_v, max_v
        elif "-" in base:
            lo_s, hi_s = base.split("-", 1)
            lo, hi = int(lo_s), int(hi_s)
        else:
            val = int(base)
            lo, hi = val, val

        if is_dow:
            lo = 0 if lo == 7 else lo
            hi = 0 if hi == 7 else hi
        if lo < min_v or hi > max_v or lo > hi:
            raise ValueError(f"Cron field out of range [{min_v}, {max_v}]: {token!r}")
        values.update(range(lo, hi + 1, step))
    return frozenset(values)


def parse_cron_fields(expr: str) -> tuple[frozenset[int], ...]:
    """Parse a 5-field cron expression or raise AppError(SCHEDULE_INVALID_EXPR)."""
    parts = expr.strip().split()
    if len(parts) != 5:
        raise AppError(
            ErrorCode.SCHEDULE_INVALID_EXPR,
            f"Cron expression must have 5 fields, got {len(parts)}",
        )
    try:
        return tuple(
            _parse_cron_field(parts[i], lo, hi, is_dow=(i == 4))
            for i, (lo, hi) in enumerate(_FIELD_BOUNDS)
        )
    except ValueError as exc:
        raise AppError(ErrorCode.SCHEDULE_INVALID_EXPR, str(exc)) from exc


def parse_interval_seconds(expr: str) -> int:
    """Parse an interval expression like '60', '30s', '5m', '2h', '1d'."""
    match = _INTERVAL_RE.fullmatch(expr.strip())
    if not match:
        raise AppError(
            ErrorCode.SCHEDULE_INVALID_EXPR,
            f"Invalid interval expression: {expr!r}",
        )
    amount = int(match.group(1))
    unit = match.group(2) or "s"
    mult = {"s": 1, "m": 60, "h": 3600, "d": 86400}[unit]
    return amount * mult


def _get_zone(timezone: str) -> ZoneInfo:
    if timezone not in _VALID_TZS:
        raise AppError(
            ErrorCode.SCHEDULE_INVALID_EXPR, f"Unknown IANA timezone: {timezone!r}"
        )
    return ZoneInfo(timezone)


def _local_exists(dt_local: datetime, tz: ZoneInfo) -> bool:
    utc_dt = dt_local.replace(tzinfo=tz, fold=0).astimezone(UTC)
    roundtrip = utc_dt.astimezone(tz)
    return (
        roundtrip.year == dt_local.year
        and roundtrip.month == dt_local.month
        and roundtrip.day == dt_local.day
        and roundtrip.hour == dt_local.hour
        and roundtrip.minute == dt_local.minute
    )


def next_runs(
    *,
    kind: ScheduleKind,
    expr: str,
    timezone: str = "UTC",
    after: datetime | None = None,
    count: int = 5,
) -> list[datetime]:
    """Compute the next `count` UTC run timestamps after `after`."""
    tz = _get_zone(timezone)
    base_utc = (after or datetime.now(UTC)).astimezone(UTC)
    if count <= 0:
        return []

    if kind == ScheduleKind.once:
        try:
            target = datetime.fromisoformat(expr.strip())
        except ValueError as exc:
            raise AppError(
                ErrorCode.SCHEDULE_INVALID_EXPR, f"Invalid once datetime: {expr!r}"
            ) from exc
        if target.tzinfo is None:
            target = target.replace(tzinfo=tz)
        target_utc = target.astimezone(UTC)
        return [target_utc] if target_utc > base_utc else []

    if kind == ScheduleKind.interval:
        secs = parse_interval_seconds(expr)
        return [base_utc + timedelta(seconds=secs * i) for i in range(1, count + 1)]

    mins, hrs, doms, mons, dows = parse_cron_fields(expr)
    cur_local = base_utc.astimezone(tz).replace(second=0, microsecond=0) + timedelta(
        minutes=1
    )
    results: list[datetime] = []
    # Scan up to 366 days of minutes
    for _ in range(366 * 24 * 60):
        # Python weekday(): Mon=0..Sun=6 -> cron dow: Sun=0..Sat=6
        cron_dow = (cur_local.weekday() + 1) % 7
        if (
            cur_local.minute in mins
            and cur_local.hour in hrs
            and cur_local.day in doms
            and cur_local.month in mons
            and cron_dow in dows
            and _local_exists(cur_local, tz)
        ):
            candidate_utc = cur_local.replace(tzinfo=tz, fold=0).astimezone(UTC)
            if candidate_utc > base_utc and (
                not results or candidate_utc > results[-1]
            ):
                results.append(candidate_utc)
                if len(results) >= count:
                    break
        cur_local = (cur_local + timedelta(minutes=1)).replace(tzinfo=None)
    return results


__all__ = ["next_runs", "parse_cron_fields", "parse_interval_seconds"]
