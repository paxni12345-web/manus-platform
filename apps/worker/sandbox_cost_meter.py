"""Worker sandbox cost meter converting duration telemetry into MeterEvents.

Callers: apps.worker.runner, sandbox reaper/monitor, and cost meter unit tests.
Constraints: Uses exact Decimal math without IEEE-754 float rounding; <= 300 LOC.
"""

from __future__ import annotations

import inspect
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol

from packages.contracts.billing import MeterEvent, MeterKind
from packages.contracts.errors import AppError, ErrorCode

DEFAULT_SANDBOX_RATE_PER_SECOND = Decimal("0.0001")


class MeterSink(Protocol):
    """Structural protocol for async or sync MeterEvent consumers."""

    def record(self, event: MeterEvent) -> Any: ...


@dataclass(frozen=True, slots=True)
class SandboxTelemetry:
    """Measured sandbox runtime resource duration sample."""

    sandbox_id: str
    duration_seconds: Decimal
    task_id: str | None = None
    owner: str = ""
    cpu_cores: Decimal = Decimal("1")
    memory_gb: Decimal = Decimal("1")
    unit_cost_per_second: Decimal = DEFAULT_SANDBOX_RATE_PER_SECOND


class SandboxCostMeter:
    """Converts sandbox duration telemetry into exact Decimal MeterEvents."""

    def __init__(
        self, *, default_unit_cost_per_second: Decimal = DEFAULT_SANDBOX_RATE_PER_SECOND
    ) -> None:
        if default_unit_cost_per_second < Decimal("0"):
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "default_unit_cost_per_second must be non-negative.",
            )
        self._default_rate = default_unit_cost_per_second

    def meter_duration(self, telemetry: SandboxTelemetry) -> MeterEvent:
        """Convert SandboxTelemetry into a MeterEvent(kind=MeterKind.sandbox)."""
        if telemetry.duration_seconds < Decimal("0"):
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Sandbox duration_seconds must be non-negative.",
            )
        if telemetry.cpu_cores <= Decimal("0"):
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Sandbox cpu_cores must be positive.",
            )
        if telemetry.unit_cost_per_second < Decimal("0"):
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Sandbox unit_cost_per_second must be non-negative.",
            )
        rate = telemetry.unit_cost_per_second
        effective_qty = telemetry.duration_seconds * telemetry.cpu_cores
        return MeterEvent(
            kind=MeterKind.sandbox,
            qty=effective_qty,
            unit_cost=rate,
            task_id=telemetry.task_id,
            owner=telemetry.owner,
            ref=f"sandbox:{telemetry.sandbox_id}",
        )

    def meter_from_ms(
        self,
        *,
        sandbox_id: str,
        duration_ms: int,
        task_id: str | None = None,
        owner: str = "",
        cpu_cores: Decimal = Decimal("1"),
        unit_cost_per_second: Decimal | None = None,
    ) -> MeterEvent:
        """Convert millisecond duration into a MeterEvent using Decimal division."""
        if duration_ms < 0:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Sandbox duration_ms must be non-negative.",
            )
        seconds = Decimal(duration_ms) / Decimal("1000")
        return self.meter_duration(
            SandboxTelemetry(
                sandbox_id=sandbox_id,
                duration_seconds=seconds,
                task_id=task_id,
                owner=owner,
                cpu_cores=cpu_cores,
                unit_cost_per_second=(
                    unit_cost_per_second
                    if unit_cost_per_second is not None
                    else self._default_rate
                ),
            )
        )

    async def emit(
        self,
        telemetry: SandboxTelemetry,
        *,
        sink: MeterSink | None = None,
    ) -> MeterEvent:
        """Build MeterEvent from telemetry and optionally forward to a MeterSink."""
        event = self.meter_duration(telemetry)
        if sink is not None:
            res = sink.record(event)
            if inspect.isawaitable(res):
                await res
        return event

    @staticmethod
    def total_cost(events: Sequence[MeterEvent]) -> Decimal:
        """Return exact Decimal sum of total_cost across MeterEvents."""
        total = Decimal("0")
        for event in events:
            total += event.total_cost
        return total


__all__ = [
    "DEFAULT_SANDBOX_RATE_PER_SECOND",
    "MeterSink",
    "SandboxCostMeter",
    "SandboxTelemetry",
]
