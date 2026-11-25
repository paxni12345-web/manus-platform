"""Unit tests for per-sandbox cost accounting and billing metering."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from packages.sandbox.cost_accounting import (
    InMemoryMeteringSink,
    ResourceRates,
    SandboxCostAccountant,
    SandboxUsageSample,
)


async def test_calculate_cost_matches_exact_decimal_rates() -> None:
    rates = ResourceRates(
        cpu_core_second_usd=Decimal("0.000010"),
        ram_gb_second_usd=Decimal("0.000005"),
        disk_gb_second_usd=Decimal("0.000002"),
        egress_gb_usd=Decimal("0.100000"),
    )
    accountant = SandboxCostAccountant(rates=rates)
    sample = SandboxUsageSample(
        sandbox_id="sbx-1",
        task_id="task-1",
        org_id="org-1",
        duration_seconds=Decimal("100"),
        cpu_cores=Decimal("2"),
        memory_mb=2048,
        disk_mb=4096,
        egress_bytes=1024 * 1024 * 1024,
    )
    # cpu: 200*0.00001 = 0.002; ram: 200*0.000005 = 0.001
    # disk: 400*0.000002 = 0.0008; egress: 1*0.1 = 0.1 -> 0.103800
    assert accountant.calculate_cost(sample) == Decimal("0.103800")


async def test_session_accounting_emits_event_for_actual_duration() -> None:
    sink = InMemoryMeteringSink()
    accountant = SandboxCostAccountant(sink=sink)
    t0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    t1 = t0 + timedelta(seconds=60)

    accountant.start_session(
        "sbx-2",
        "task-2",
        "org-2",
        cpu_cores=1.5,
        memory_mb=1024,
        disk_mb=2048,
        started_at=t0,
    )
    event = await accountant.finish_session("sbx-2", egress_bytes=0, ended_at=t1)
    assert event is not None
    assert event.cpu_core_seconds == Decimal("90.0")
    assert event.ram_gb_seconds == Decimal("60.0")
    assert event.disk_gb_seconds == Decimal("120.0")
    assert len(sink.events) == 1
    assert sink.events[0] == event

    # Finishing unknown or already-finished session returns None.
    assert await accountant.finish_session("sbx-2") is None
