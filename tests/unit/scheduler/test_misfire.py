"""Unit tests for misfire policies (skip, run_once, bounded catch_up)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.contracts.schedule import MisfirePolicy
from packages.scheduler.misfire import resolve_misfires


def test_resolve_misfires_all_policies() -> None:
    base = datetime(2026, 11, 21, 10, 0, tzinfo=UTC)
    missed = [base + timedelta(minutes=i) for i in range(6)]

    assert resolve_misfires(policy=MisfirePolicy.skip, missed_times=missed) == []
    assert resolve_misfires(policy=MisfirePolicy.run_once, missed_times=missed) == [
        missed[-1]
    ]
    assert (
        resolve_misfires(
            policy=MisfirePolicy.catch_up, missed_times=missed, max_catch_up=3
        )
        == missed[-3:]
    )
