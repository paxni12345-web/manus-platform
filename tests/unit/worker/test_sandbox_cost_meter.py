"""Unit tests for worker SandboxCostMeter: exact Decimal duration metering."""

from __future__ import annotations

from decimal import Decimal

import pytest

from apps.worker.sandbox_cost_meter import SandboxCostMeter, SandboxTelemetry
from packages.contracts.billing import MeterEvent, MeterKind
from packages.contracts.errors import AppError


@pytest.mark.asyncio
async def test_sandbox_cost_meter_exact_decimal_totals() -> None:
    meter = SandboxCostMeter(default_unit_cost_per_second=Decimal("0.0002"))
    recorded: list[MeterEvent] = []

    class Sink:
        async def record(self, event: MeterEvent) -> None:
            recorded.append(event)

    ev1 = await meter.emit(
        SandboxTelemetry(
            sandbox_id="sbx_1",
            duration_seconds=Decimal("12.5"),
            task_id="tsk_1",
            owner="usr_1",
            cpu_cores=Decimal("2"),
            unit_cost_per_second=Decimal("0.0002"),
        ),
        sink=Sink(),
    )
    ev2 = meter.meter_from_ms(
        sandbox_id="sbx_2",
        duration_ms=1500,
        task_id="tsk_1",
        owner="usr_1",
        cpu_cores=Decimal("1"),
    )

    assert ev1.kind == MeterKind.sandbox
    assert ev1.qty == Decimal("25.0")
    assert ev1.total_cost == Decimal("0.00500")
    assert ev2.qty == Decimal("1.5")
    assert ev2.total_cost == Decimal("0.00030")
    assert SandboxCostMeter.total_cost([ev1, ev2]) == Decimal("0.00530")
    assert recorded == [ev1]


def test_sandbox_cost_meter_rejects_negative_duration() -> None:
    meter = SandboxCostMeter()
    with pytest.raises(AppError):
        meter.meter_duration(
            SandboxTelemetry(sandbox_id="sbx_bad", duration_seconds=Decimal("-1"))
        )
    with pytest.raises(AppError):
        meter.meter_from_ms(sandbox_id="sbx_bad", duration_ms=-5)
