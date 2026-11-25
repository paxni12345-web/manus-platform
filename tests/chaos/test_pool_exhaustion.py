"""Chaos tests for sandbox warm-pool exhaustion, quota failures, and recovery."""

from __future__ import annotations

from typing import Any

import pytest

from packages.sandbox.operator.handlers import InMemoryClusterClient
from packages.sandbox.operator.pool_controller import (
    PoolConfig,
    PoolController,
    compute_desired_pool_size,
)


class QuotaBoundedClusterClient(InMemoryClusterClient):
    """InMemoryClusterClient with unique pod names and quota exhaustion simulation."""

    def __init__(self, *, hard_pod_limit: int) -> None:
        super().__init__()
        self.hard_pod_limit = hard_pod_limit
        self._seq = 0

    async def apply(self, manifest: dict[str, Any]) -> dict[str, Any]:
        if manifest.get("kind") == "Pod":
            ns = str(manifest.get("metadata", {}).get("namespace", "default"))
            current = await self.list_pods(ns)
            if len(current) >= self.hard_pod_limit:
                raise RuntimeError("pods is forbidden: exceeded quota")
            self._seq += 1
            manifest["metadata"]["name"] = f"sbx-pool-{self._seq}"
        return await super().apply(manifest)


@pytest.mark.chaos
async def test_pool_exhaustion_clamps_to_max_ready_and_scales_back_down() -> None:
    """Extreme burst demand clamps at max_ready and scales cleanly back to min_ready."""
    cfg = PoolConfig(
        name="default",
        namespace="manus-sandboxes",
        image="sbx:1",
        min_ready=2,
        max_ready=5,
    )
    assert compute_desired_pool_size(cfg, request_rate_per_min=5000.0) == 5

    controller = PoolController(cluster=QuotaBoundedClusterClient(hard_pod_limit=100))
    burst = await controller.reconcile_pool(cfg, request_rate_per_min=5000.0)
    assert burst.desired_ready == 5
    assert burst.current_ready == 5
    assert len(burst.created_pods) == 5

    idle = await controller.reconcile_pool(cfg, request_rate_per_min=0.0)
    assert idle.desired_ready == 2
    assert idle.current_ready == 2
    assert len(idle.removed_pods) == 3


@pytest.mark.chaos
async def test_pool_recovers_after_cluster_quota_exhaustion() -> None:
    """Pool preserves existing pods on quota error and recovers once quota lifts."""
    cluster = QuotaBoundedClusterClient(hard_pod_limit=3)
    controller = PoolController(cluster=cluster)
    cfg = PoolConfig(
        name="burst",
        namespace="manus-sandboxes",
        image="sbx:1",
        min_ready=2,
        max_ready=6,
    )

    with pytest.raises(RuntimeError, match="exceeded quota"):
        await controller.reconcile_pool(cfg, request_rate_per_min=120.0)

    assert len(await cluster.list_pods("manus-sandboxes")) == 3

    cluster.hard_pod_limit = 10
    recovered = await controller.reconcile_pool(cfg, request_rate_per_min=120.0)
    assert recovered.current_ready == recovered.desired_ready
    assert len(await cluster.list_pods("manus-sandboxes")) == recovered.desired_ready
