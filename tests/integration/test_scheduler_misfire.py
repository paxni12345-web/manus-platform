"""Integration test: scheduler misfire policies (skip, run_once, bounded catch_up)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.contracts.schedule import MisfirePolicy
from packages.scheduler.misfire import resolve_misfires


@pytest.mark.integration
def test_scheduler_misfire_policies_behavior() -> None:
    base = datetime(2026, 11, 21, 8, 0, tzinfo=UTC)
    missed = [base + timedelta(hours=i) for i in range(10)]

    assert resolve_misfires(policy=MisfirePolicy.skip, missed_times=missed) == []
    assert resolve_misfires(policy=MisfirePolicy.run_once, missed_times=missed) == [
        missed[-1]
    ]
    caught = resolve_misfires(
        policy=MisfirePolicy.catch_up, missed_times=missed, max_catch_up=4
    )
    assert len(caught) == 4
    assert caught == missed[-4:]
