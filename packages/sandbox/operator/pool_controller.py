"""Warm sandbox pool controller with demand-driven autoscaling.

Callers: Operator main loop and pool autoscaling unit tests.
Constraints: Pure Python math + OperatorClusterClient; zero static kopf import.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from packages.contracts.common import new_ulid
from packages.contracts.sandbox import SandboxSpec
from packages.sandbox.operator.handlers import (
    InMemoryClusterClient,
    OperatorClusterClient,
)
from packages.sandbox.operator.metrics import OperatorMetrics
from packages.sandbox.providers.k8s import build_sandbox_pod_manifest


@dataclass(frozen=True, slots=True)
class PoolConfig:
    """Desired warm-pool bounds and autoscaling target."""

    name: str
    namespace: str
    image: str
    min_ready: int = 2
    max_ready: int = 20
    target_utilization: float = 0.7
    runtime_class: str = "gvisor"


@dataclass(frozen=True, slots=True)
class PoolReconcileResult:
    """Result of a single warm-pool reconciliation pass."""

    pool_name: str
    current_ready: int
    desired_ready: int
    created_pods: tuple[str, ...]
    removed_pods: tuple[str, ...]


def compute_desired_pool_size(
    config: PoolConfig,
    *,
    request_rate_per_min: float,
    avg_boot_seconds: float = 4.0,
) -> int:
    """Compute target warm-pool size from request arrival rate and boot time."""
    if request_rate_per_min <= 0:
        return config.min_ready
    in_flight_demand = (request_rate_per_min / 60.0) * max(1.0, avg_boot_seconds)
    headroom = in_flight_demand / max(0.1, config.target_utilization)
    desired = math.ceil(headroom) + config.min_ready
    return max(config.min_ready, min(config.max_ready, desired))


class PoolController:
    """Maintains warm pre-booted sandbox Pods according to PoolConfig."""

    def __init__(
        self,
        cluster: OperatorClusterClient | None = None,
        metrics: OperatorMetrics | None = None,
    ) -> None:
        self.cluster: OperatorClusterClient = cluster or InMemoryClusterClient()
        self.metrics = metrics or OperatorMetrics()

    async def reconcile_pool(
        self,
        config: PoolConfig,
        *,
        request_rate_per_min: float = 0.0,
    ) -> PoolReconcileResult:
        """Scale warm pool pods up or down to match desired ready count."""
        pods = await self.cluster.list_pods(config.namespace)
        pool_pods = [
            p
            for p in pods
            if p.get("metadata", {}).get("labels", {}).get("manus.ai/pool")
            == config.name
        ]
        desired = compute_desired_pool_size(
            config, request_rate_per_min=request_rate_per_min
        )
        created: list[str] = []
        removed: list[str] = []

        if len(pool_pods) < desired:
            needed = desired - len(pool_pods)
            for _ in range(needed):
                sid = new_ulid()
                pod = build_sandbox_pod_manifest(
                    sid,
                    "warm-pool",
                    SandboxSpec(image=config.image),
                    namespace=config.namespace,
                    runtime_class=config.runtime_class,
                )
                pod["metadata"]["labels"]["manus.ai/pool"] = config.name
                await self.cluster.apply(pod)
                created.append(str(pod["metadata"]["name"]))
        elif len(pool_pods) > desired:
            excess = len(pool_pods) - desired
            for pod in pool_pods[:excess]:
                name = str(pod["metadata"]["name"])
                await self.cluster.delete("Pod", name, config.namespace)
                removed.append(name)

        final_ready = len(pool_pods) + len(created) - len(removed)
        self.metrics.set_pool_gauge(config.name, ready=final_ready, desired=desired)
        return PoolReconcileResult(
            pool_name=config.name,
            current_ready=final_ready,
            desired_ready=desired,
            created_pods=tuple(created),
            removed_pods=tuple(removed),
        )


__all__ = [
    "PoolConfig",
    "PoolController",
    "PoolReconcileResult",
    "compute_desired_pool_size",
]
