"""Tests for warm pool SLA acquisition and clean release."""

from __future__ import annotations

from packages.contracts.sandbox_ext2 import PoolProfile
from packages.sandbox.ext2.pools.warm_pool import WarmPool


def test_acquire_within_sla_and_release_cleans_state() -> None:
    profile = PoolProfile(name="std", warm_min=2, warm_max=5)
    pool = WarmPool([profile])

    assert pool.idle_count("std") == 2
    inst = pool.acquire("std", task_id="task-1")
    assert inst.leased_to_task == "task-1"
    # Pool replenished automatically to keep zero cold-start violations.
    assert pool.idle_count("std") == 2

    inst.dirty_paths.add("/workspace/secret.txt")
    inst.env_overrides["TEMP_KEY"] = "val"
    released = pool.release(inst.instance_id)
    assert released.leased_to_task is None
    assert released.dirty_paths == set()
    assert released.env_overrides == {}
