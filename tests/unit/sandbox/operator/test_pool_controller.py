"""Unit tests for PoolController warm-pool scaling up and down."""

from __future__ import annotations

import pytest

from packages.sandbox.operator.handlers import InMemoryClusterClient
from packages.sandbox.operator.pool_controller import (
    PoolConfig,
    PoolController,
    compute_desired_pool_size,
)


def test_compute_desired_pool_size_bounds() -> None:
    cfg = PoolConfig(
        name="minimal",
        namespace="manus-sandboxes",
        image="manus/sandbox-minimal:latest",
        min_ready=2,
        max_ready=6,
        target_utilization=0.5,
    )
    assert compute_desired_pool_size(cfg, request_rate_per_min=0.0) == 2
    assert compute_desired_pool_size(cfg, request_rate_per_min=30.0) == 6
    assert compute_desired_pool_size(cfg, request_rate_per_min=600.0) == 6


async def test_pool_controller_scales_up_and_down(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    counter = 0

    def next_id() -> str:
        nonlocal counter
        counter += 1
        return f"pool{counter:08d}00000000000000"

    monkeypatch.setattr("packages.sandbox.operator.pool_controller.new_ulid", next_id)
    cluster = InMemoryClusterClient()
    ctrl = PoolController(cluster=cluster)
    cfg = PoolConfig(
        name="minimal",
        namespace="manus-sandboxes",
        image="manus/sandbox-minimal:latest",
        min_ready=2,
        max_ready=5,
        target_utilization=0.5,
    )

    up = await ctrl.reconcile_pool(cfg, request_rate_per_min=30.0)
    assert up.desired_ready == 5
    assert up.current_ready == 5
    assert len(up.created_pods) == 5
    assert up.removed_pods == ()

    down = await ctrl.reconcile_pool(cfg, request_rate_per_min=0.0)
    assert down.desired_ready == 2
    assert down.current_ready == 2
    assert len(down.removed_pods) == 3
    assert len(await cluster.list_pods("manus-sandboxes")) == 2
