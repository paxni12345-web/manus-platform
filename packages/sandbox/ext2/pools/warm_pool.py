"""Warm sandbox pool keyed by PoolProfile with SLA acquisition and clean release."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.sandbox_ext2 import PoolProfile


class WarmPoolExhaustedError(RuntimeError):
    """Raised when no healthy warm instance is available and cold start is barred."""


@dataclass(slots=True)
class WarmInstance:
    """Pre-warmed sandbox instance ready for immediate assignment."""

    instance_id: str
    profile_name: str
    image_variant: str
    residency_region: str
    healthy: bool = True
    leased_to_task: str | None = None
    dirty_paths: set[str] = field(default_factory=set)
    env_overrides: dict[str, str] = field(default_factory=dict)
    created_at: datetime = field(default_factory=utc_now)


class WarmPool:
    """Maintain pre-warmed sandbox instances with zero idle cold-start violations."""

    def __init__(self, profiles: list[PoolProfile]) -> None:
        self._profiles: dict[str, PoolProfile] = {p.name: p for p in profiles}
        self._instances: dict[str, WarmInstance] = {}
        self.replenish_all()

    def replenish_all(self) -> int:
        """Ensure every profile has at least ``warm_min`` healthy idle instances."""
        created = 0
        for profile in self._profiles.values():
            idle_count = sum(
                1
                for inst in self._instances.values()
                if inst.profile_name == profile.name
                and inst.leased_to_task is None
                and inst.healthy
            )
            needed = max(0, profile.warm_min - idle_count)
            for _ in range(needed):
                inst = WarmInstance(
                    instance_id=new_ulid(),
                    profile_name=profile.name,
                    image_variant=profile.image_variant,
                    residency_region=profile.residency_region,
                )
                self._instances[inst.instance_id] = inst
                created += 1
        return created

    def acquire(
        self,
        profile_name: str,
        task_id: str,
        *,
        allow_cold_fallback: bool = False,
    ) -> WarmInstance:
        """Acquire a healthy warm instance for ``task_id`` within SLA."""
        profile = self._profiles.get(profile_name)
        if profile is None:
            raise KeyError(f"Unknown pool profile: {profile_name}")

        for inst in self._instances.values():
            if (
                inst.profile_name == profile_name
                and inst.leased_to_task is None
                and inst.healthy
            ):
                inst.leased_to_task = task_id
                self.replenish_all()
                return inst

        if not allow_cold_fallback:
            raise WarmPoolExhaustedError(
                f"No warm healthy instances available for profile {profile_name}"
            )

        cold = WarmInstance(
            instance_id=new_ulid(),
            profile_name=profile.name,
            image_variant=profile.image_variant,
            residency_region=profile.residency_region,
            leased_to_task=task_id,
        )
        self._instances[cold.instance_id] = cold
        return cold

    def release(self, instance_id: str) -> WarmInstance:
        """Sanitize and return a leased instance to the warm pool."""
        inst = self._instances.get(instance_id)
        if inst is None:
            raise KeyError(f"Unknown instance_id: {instance_id}")
        inst.leased_to_task = None
        inst.dirty_paths.clear()
        inst.env_overrides.clear()
        return inst

    def mark_unhealthy(self, instance_id: str) -> None:
        """Mark an instance unhealthy and replenish the profile."""
        inst = self._instances.get(instance_id)
        if inst is not None:
            inst.healthy = False
            self.replenish_all()

    def idle_count(self, profile_name: str) -> int:
        """Return count of healthy idle instances for a profile."""
        return sum(
            1
            for inst in self._instances.values()
            if inst.profile_name == profile_name
            and inst.leased_to_task is None
            and inst.healthy
        )
