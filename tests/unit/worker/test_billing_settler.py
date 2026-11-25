"""Unit tests for apps/worker/billing_settler.py (orphan holds and period close)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from apps.worker.billing_settler import BillingSettler, OpenHoldRecord
from packages.contracts.billing import MeterEvent, MeterKind


@dataclass
class InMemoryHoldStore:
    holds: dict[str, OpenHoldRecord] = field(default_factory=dict)
    active_tasks: set[str] = field(default_factory=set)
    balances: dict[str, Decimal] = field(default_factory=dict)

    async def list_open_holds(self) -> list[OpenHoldRecord]:
        return list(self.holds.values())

    async def release_hold(self, hold_id: str, *, reason: str = "") -> Decimal:
        rec = self.holds.pop(hold_id, None)
        if rec is None:
            return Decimal("0")
        self.balances[rec.owner] = (
            self.balances.get(rec.owner, Decimal("0")) + rec.amount
        )
        return rec.amount

    async def is_task_active(self, task_id: str) -> bool:
        return task_id in self.active_tasks


@dataclass
class InMemoryMeteringStore:
    events: list[MeterEvent] = field(default_factory=list)
    settlements: dict[str, Decimal] = field(default_factory=dict)

    async def list_unbilled_events(self, period: str) -> list[MeterEvent]:
        return list(self.events)

    async def record_period_settlement(
        self,
        *,
        period: str,
        owner: str,
        total_credits: Decimal,
        by_kind: dict[MeterKind, Decimal],
        idempotency_key: str,
    ) -> bool:
        if idempotency_key in self.settlements:
            return False
        self.settlements[idempotency_key] = total_credits
        return True


@pytest.mark.asyncio
async def test_billing_settler_releases_orphaned_holds_only() -> None:
    now = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)
    store = InMemoryHoldStore(
        holds={
            "hold_orphan": OpenHoldRecord(
                hold_id="hold_orphan",
                owner="user_1",
                task_id="task_dead",
                amount=Decimal("40.00"),
                created_at=now - timedelta(minutes=45),
            ),
            "hold_active": OpenHoldRecord(
                hold_id="hold_active",
                owner="user_1",
                task_id="task_alive",
                amount=Decimal("20.00"),
                created_at=now - timedelta(minutes=45),
            ),
            "hold_fresh": OpenHoldRecord(
                hold_id="hold_fresh",
                owner="user_1",
                task_id="task_new",
                amount=Decimal("10.00"),
                created_at=now - timedelta(minutes=5),
            ),
        },
        active_tasks={"task_alive"},
        balances={"user_1": Decimal("30.00")},
    )
    metering = InMemoryMeteringStore(
        events=[
            MeterEvent(
                kind=MeterKind.llm,
                qty=Decimal("1000"),
                unit_cost=Decimal("0.002"),
                owner="user_1",
            ),
            MeterEvent(
                kind=MeterKind.sandbox,
                qty=Decimal("10"),
                unit_cost=Decimal("0.5"),
                owner="user_1",
            ),
        ]
    )
    settler = BillingSettler(
        hold_store=store,
        metering_store=metering,
        hold_ttl_seconds=1800,
    )

    res1 = await settler.run_once(period="2026-11", now=now)
    assert res1.released_hold_ids == ("hold_orphan",)
    assert res1.released_credits == Decimal("40.00")
    assert store.balances["user_1"] == Decimal("70.00")
    assert "hold_active" in store.holds
    assert "hold_fresh" in store.holds
    assert res1.settled_owners == ("user_1",)
    assert res1.settled_credits == Decimal("7.000")

    # Second sweep is idempotent
    res2 = await settler.run_once(period="2026-11", now=now)
    assert res2.released_hold_ids == ()
    assert res2.released_credits == Decimal("0")
    assert res2.settled_owners == ()
