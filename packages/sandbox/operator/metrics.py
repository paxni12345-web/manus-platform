"""In-memory and Prometheus-text metrics collector for the sandbox operator.

Callers: Operator handlers, pool controller, reaper, and metrics endpoint.
Constraints: Pure Python counters/gauges; zero external prometheus_client dep.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class OperatorMetrics:
    """Tracks reconcile, warm pool, reaper, and quota metrics for the operator."""

    claims_reconciled_total: int = 0
    claims_failed_total: int = 0
    claims_deleted_total: int = 0
    pods_reaped_total: int = 0
    pool_scale_events_total: int = 0
    warm_pool_ready: dict[str, int] = field(default_factory=dict)
    warm_pool_desired: dict[str, int] = field(default_factory=dict)
    reconcile_durations_ms: list[float] = field(default_factory=list)

    def inc_reconciled(self, duration_ms: float = 0.0) -> None:
        """Record a successful SandboxClaim reconciliation."""
        self.claims_reconciled_total += 1
        if duration_ms >= 0.0:
            self.reconcile_durations_ms.append(duration_ms)

    def inc_failed(self) -> None:
        """Record a failed reconciliation."""
        self.claims_failed_total += 1

    def inc_deleted(self) -> None:
        """Record a deleted SandboxClaim."""
        self.claims_deleted_total += 1

    def inc_reaped(self, count: int = 1) -> None:
        """Record orphaned or expired pods reaped."""
        self.pods_reaped_total += max(0, count)

    def set_pool_gauge(self, pool_name: str, *, ready: int, desired: int) -> None:
        """Update warm pool ready and desired gauges for pool_name."""
        self.warm_pool_ready[pool_name] = ready
        self.warm_pool_desired[pool_name] = desired
        self.pool_scale_events_total += 1

    def render_prometheus(self) -> str:
        """Render operator metrics in Prometheus text exposition format."""
        lines = [
            f"manus_operator_claims_reconciled_total {self.claims_reconciled_total}",
            f"manus_operator_claims_failed_total {self.claims_failed_total}",
            f"manus_operator_claims_deleted_total {self.claims_deleted_total}",
            f"manus_operator_pods_reaped_total {self.pods_reaped_total}",
            f"manus_operator_pool_scale_events_total {self.pool_scale_events_total}",
        ]
        for pool, val in sorted(self.warm_pool_ready.items()):
            lines.append(f'manus_operator_warm_pool_ready{{pool="{pool}"}} {val}')
        for pool, val in sorted(self.warm_pool_desired.items()):
            lines.append(f'manus_operator_warm_pool_desired{{pool="{pool}"}} {val}')
        return "\n".join(lines) + "\n"


__all__ = ["OperatorMetrics"]
