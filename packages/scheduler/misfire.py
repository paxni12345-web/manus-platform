"""Misfire policy resolution (skip, run_once, bounded catch_up).

Callers: SchedulerRunner and unit tests.
Constraints: catch_up is strictly bounded to max_catch_up runs.
"""

from __future__ import annotations

from datetime import datetime

from packages.contracts.schedule import MisfirePolicy


def resolve_misfires(
    *,
    policy: MisfirePolicy,
    missed_times: list[datetime],
    max_catch_up: int = 5,
) -> list[datetime]:
    """Return the subset of missed scheduled times to execute according to policy."""
    if not missed_times:
        return []
    ordered = sorted(missed_times)
    if policy == MisfirePolicy.skip:
        return []
    if policy == MisfirePolicy.run_once:
        return [ordered[-1]]
    cap = max(1, max_catch_up)
    return ordered[-cap:]


__all__ = ["resolve_misfires"]
