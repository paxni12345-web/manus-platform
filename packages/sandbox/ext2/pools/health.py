"""Pool instance health probing and automatic quarantine."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from packages.sandbox.ext2.pools.warm_pool import WarmPool


@dataclass(frozen=True, slots=True)
class HealthProbeResult:
    """Outcome of probing one pool instance."""

    instance_id: str
    healthy: bool
    detail: str = ""


ProbeFn = Callable[[str], bool]


class PoolHealthMonitor:
    """Run health probes against pool instances and quarantine failed ones."""

    def __init__(self, pool: WarmPool, probe: ProbeFn) -> None:
        self._pool = pool
        self._probe = probe
        self._quarantined: set[str] = set()

    def check_instance(self, instance_id: str) -> HealthProbeResult:
        """Probe an instance; mark unhealthy in pool if probe fails."""
        ok = False
        detail = ""
        try:
            ok = self._probe(instance_id)
            detail = "ok" if ok else "probe returned False"
        except Exception as exc:
            ok = False
            detail = str(exc)

        if not ok:
            self._quarantined.add(instance_id)
            self._pool.mark_unhealthy(instance_id)
        return HealthProbeResult(instance_id=instance_id, healthy=ok, detail=detail)

    def quarantined_ids(self) -> frozenset[str]:
        """Return IDs of quarantined unhealthy instances."""
        return frozenset(self._quarantined)
