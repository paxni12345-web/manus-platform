"""Tests for pool health monitor and unhealthy instance exclusion."""

from __future__ import annotations

from packages.contracts.sandbox_ext2 import PoolProfile
from packages.sandbox.ext2.pools.health import PoolHealthMonitor
from packages.sandbox.ext2.pools.warm_pool import WarmPool


def test_unhealthy_instance_is_quarantined_and_never_leased() -> None:
    profile = PoolProfile(name="std", warm_min=1, warm_max=4)
    pool = WarmPool([profile])

    first = pool.acquire("std", task_id="probe-setup")
    pool.release(first.instance_id)

    monitor = PoolHealthMonitor(pool, probe=lambda iid: iid != first.instance_id)
    res = monitor.check_instance(first.instance_id)
    assert res.healthy is False
    assert first.instance_id in monitor.quarantined_ids()

    leased = pool.acquire("std", task_id="real-task")
    assert leased.instance_id != first.instance_id
