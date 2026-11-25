"""Orphaned sandbox instance and volume reaper."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from packages.contracts.common import utc_now


@dataclass(slots=True)
class OrphanResource:
    """Tracked sandbox container or volume with heartbeat timestamp."""

    resource_id: str
    kind: str
    owner_task_id: str
    last_heartbeat_at: datetime
    terminated: bool = False


class PoolReaper:
    """Reap orphaned sandbox instances and volumes past their idle TTL."""

    def __init__(self, orphan_ttl_seconds: int = 300) -> None:
        if orphan_ttl_seconds <= 0:
            raise ValueError("orphan_ttl_seconds must be positive")
        self.orphan_ttl_seconds = orphan_ttl_seconds
        self._resources: dict[str, OrphanResource] = {}

    def register(self, resource: OrphanResource) -> None:
        """Register or update a tracked resource."""
        self._resources[resource.resource_id] = resource

    def heartbeat(
        self,
        resource_id: str,
        *,
        now: datetime | None = None,
    ) -> None:
        """Refresh the last heartbeat timestamp for an active resource."""
        res = self._resources.get(resource_id)
        if res is not None and not res.terminated:
            res.last_heartbeat_at = _utc(now)

    def sweep(
        self,
        *,
        active_task_ids: set[str],
        now: datetime | None = None,
    ) -> list[OrphanResource]:
        """Terminate resources whose owner task is gone and TTL has elapsed."""
        current = _utc(now)
        cutoff = timedelta(seconds=self.orphan_ttl_seconds)
        reaped: list[OrphanResource] = []
        for res in self._resources.values():
            if res.terminated:
                continue
            if res.owner_task_id in active_task_ids:
                continue
            last_hb = _utc(res.last_heartbeat_at)
            if current - last_hb >= cutoff:
                res.terminated = True
                reaped.append(res)
        return reaped


def _utc(value: datetime | None) -> datetime:
    return (
        value.replace(tzinfo=UTC)
        if value and value.tzinfo is None
        else (value or utc_now())
    )
