"""Kubernetes sandbox operator runner wiring handlers, pool, reaper, and metrics.

Callers: Operator CLI/entrypoint and integration tests.
Constraints: NO static `import kopf` anywhere; pure-Python runner with optional
lazy kopf binding only inside `__main__`.
"""

from __future__ import annotations

import asyncio
import importlib
from dataclasses import dataclass, field

from packages.sandbox.operator.handlers import (
    ClaimReconciler,
    HandlerRegistry,
    InMemoryClusterClient,
    OperatorClusterClient,
)
from packages.sandbox.operator.metrics import OperatorMetrics
from packages.sandbox.operator.pool_controller import PoolConfig, PoolController
from packages.sandbox.operator.reaper import OperatorReaper


@dataclass(slots=True)
class OperatorConfig:
    """Runtime configuration for the pure-Python sandbox operator."""

    namespace: str = "manus-sandboxes"
    reap_interval_seconds: float = 30.0
    pool_configs: list[PoolConfig] = field(default_factory=list)


class SandboxOperator:
    """Coordinates SandboxClaim reconciliation, warm pools, and pod reaping."""

    def __init__(
        self,
        *,
        cluster: OperatorClusterClient | None = None,
        metrics: OperatorMetrics | None = None,
        config: OperatorConfig | None = None,
    ) -> None:
        self.cluster: OperatorClusterClient = cluster or InMemoryClusterClient()
        self.metrics = metrics or OperatorMetrics()
        self.config = config or OperatorConfig()
        self.reconciler = ClaimReconciler(self.cluster, self.metrics)
        self.pool_controller = PoolController(self.cluster, self.metrics)
        self.reaper = OperatorReaper(self.cluster, self.metrics)
        self.registry = HandlerRegistry()
        self.registry.register("claim.reconcile", self.reconciler.reconcile_claim)
        self.registry.register("claim.delete", self.reconciler.delete_claim)

    async def run_once(
        self,
        *,
        active_claim_sandbox_ids: set[str] | None = None,
        request_rate_per_min: float = 0.0,
    ) -> None:
        """Execute one pool-reconcile and reaper sweep cycle."""
        for pool_cfg in self.config.pool_configs:
            await self.pool_controller.reconcile_pool(
                pool_cfg, request_rate_per_min=request_rate_per_min
            )
        await self.reaper.reap_namespace(
            self.config.namespace,
            active_claim_sandbox_ids=active_claim_sandbox_ids,
        )

    async def run_loop(self, *, max_cycles: int | None = None) -> None:
        """Run periodic operator reconciliation until cancelled or max_cycles."""
        cycles = 0
        while max_cycles is None or cycles < max_cycles:
            await self.run_once()
            cycles += 1
            if max_cycles is not None and cycles >= max_cycles:
                break
            await asyncio.sleep(self.config.reap_interval_seconds)


def create_default_operator() -> SandboxOperator:
    """Factory returning a configured SandboxOperator instance."""
    return SandboxOperator()


if __name__ == "__main__":
    operator = create_default_operator()
    try:
        kopf = importlib.import_module("kopf")
        kopf.run()
    except ImportError:
        asyncio.run(operator.run_loop(max_cycles=1))


__all__ = [
    "OperatorConfig",
    "SandboxOperator",
    "create_default_operator",
]
