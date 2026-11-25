"""Per-sandbox CPU/RAM/disk/egress resource accounting for billing metering.

Callers: Sandbox manager, reaper, and billing metering adapters.
Constraints: Uses Decimal arithmetic for cost precision; zero DB imports.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class ResourceRates:
    """Unit prices in USD for compute, memory, disk, and egress."""

    cpu_core_second_usd: Decimal = Decimal("0.000012")
    ram_gb_second_usd: Decimal = Decimal("0.000004")
    disk_gb_second_usd: Decimal = Decimal("0.000001")
    egress_gb_usd: Decimal = Decimal("0.090000")


@dataclass(frozen=True, slots=True)
class SandboxUsageSample:
    """Measured resource consumption over a sandbox execution interval."""

    sandbox_id: str
    task_id: str
    org_id: str
    duration_seconds: Decimal
    cpu_cores: Decimal
    memory_mb: int
    disk_mb: int
    egress_bytes: int = 0
    recorded_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def cpu_core_seconds(self) -> Decimal:
        """Total CPU core-seconds consumed."""
        return self.cpu_cores * self.duration_seconds

    @property
    def ram_gb_seconds(self) -> Decimal:
        """Total memory GB-seconds consumed."""
        gb = Decimal(self.memory_mb) / Decimal(1024)
        return gb * self.duration_seconds

    @property
    def disk_gb_seconds(self) -> Decimal:
        """Total ephemeral disk GB-seconds consumed."""
        gb = Decimal(self.disk_mb) / Decimal(1024)
        return gb * self.duration_seconds

    @property
    def egress_gb(self) -> Decimal:
        """Total network egress in gigabytes."""
        return Decimal(self.egress_bytes) / Decimal(1024 * 1024 * 1024)


@dataclass(frozen=True, slots=True)
class BillingMeteringEvent:
    """Computed billing metering record emitted to a MeteringSink."""

    sandbox_id: str
    task_id: str
    org_id: str
    cpu_core_seconds: Decimal
    ram_gb_seconds: Decimal
    disk_gb_seconds: Decimal
    egress_bytes: int
    total_cost_usd: Decimal
    recorded_at: datetime


@runtime_checkable
class MeteringSink(Protocol):
    """Port for forwarding sandbox usage events to billing metering."""

    async def emit(self, event: BillingMeteringEvent) -> None:
        """Persist or enqueue a billing metering event."""
        ...


@dataclass(slots=True)
class InMemoryMeteringSink:
    """In-memory MeteringSink for tests and offline dry-run accounting."""

    events: list[BillingMeteringEvent] = field(default_factory=list)

    async def emit(self, event: BillingMeteringEvent) -> None:
        self.events.append(event)


class SandboxCostAccountant:
    """Computes resource usage costs and emits BillingMeteringEvent records."""

    def __init__(
        self,
        sink: MeteringSink | None = None,
        *,
        rates: ResourceRates | None = None,
    ) -> None:
        self._sink: MeteringSink = sink or InMemoryMeteringSink()
        self._rates = rates or ResourceRates()
        self._active_started: dict[
            str, tuple[str, str, datetime, Decimal, int, int]
        ] = {}

    def start_session(
        self,
        sandbox_id: str,
        task_id: str,
        org_id: str,
        *,
        cpu_cores: float,
        memory_mb: int,
        disk_mb: int,
        started_at: datetime | None = None,
    ) -> None:
        """Record the start time and allocated resources of a sandbox."""
        ts = started_at or datetime.now(UTC)
        self._active_started[sandbox_id] = (
            task_id,
            org_id,
            ts,
            Decimal(str(cpu_cores)),
            memory_mb,
            disk_mb,
        )

    def calculate_cost(self, sample: SandboxUsageSample) -> Decimal:
        """Compute exact USD cost for a SandboxUsageSample."""
        cost = (
            sample.cpu_core_seconds * self._rates.cpu_core_second_usd
            + sample.ram_gb_seconds * self._rates.ram_gb_second_usd
            + sample.disk_gb_seconds * self._rates.disk_gb_second_usd
            + sample.egress_gb * self._rates.egress_gb_usd
        )
        return cost.quantize(Decimal("0.000001"))

    async def record_sample(self, sample: SandboxUsageSample) -> BillingMeteringEvent:
        """Compute cost for sample and emit to the configured MeteringSink."""
        event = BillingMeteringEvent(
            sandbox_id=sample.sandbox_id,
            task_id=sample.task_id,
            org_id=sample.org_id,
            cpu_core_seconds=sample.cpu_core_seconds,
            ram_gb_seconds=sample.ram_gb_seconds,
            disk_gb_seconds=sample.disk_gb_seconds,
            egress_bytes=sample.egress_bytes,
            total_cost_usd=self.calculate_cost(sample),
            recorded_at=sample.recorded_at,
        )
        await self._sink.emit(event)
        return event

    async def finish_session(
        self,
        sandbox_id: str,
        *,
        egress_bytes: int = 0,
        ended_at: datetime | None = None,
    ) -> BillingMeteringEvent | None:
        """Close an active sandbox session and emit its metering event."""
        entry = self._active_started.pop(sandbox_id, None)
        if entry is None:
            return None
        task_id, org_id, started_at, cpu, mem_mb, disk_mb = entry
        end = ended_at or datetime.now(UTC)
        elapsed = max(Decimal("0"), Decimal(str((end - started_at).total_seconds())))
        sample = SandboxUsageSample(
            sandbox_id=sandbox_id,
            task_id=task_id,
            org_id=org_id,
            duration_seconds=elapsed,
            cpu_cores=cpu,
            memory_mb=mem_mb,
            disk_mb=disk_mb,
            egress_bytes=egress_bytes,
            recorded_at=end,
        )
        return await self.record_sample(sample)


__all__ = [
    "BillingMeteringEvent",
    "InMemoryMeteringSink",
    "MeteringSink",
    "ResourceRates",
    "SandboxCostAccountant",
    "SandboxUsageSample",
]
