"""Unit tests for packages/agent_core/integration/billing_flow.py."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

import pytest

from packages.agent_core.integration.billing_flow import BillingFlow
from packages.contracts.events.base import EventType
from packages.contracts.task import TaskStatus


@dataclass
class InMemoryReserve:
    balances: dict[str, Decimal] = field(default_factory=dict)
    holds: dict[str, tuple[str, Decimal]] = field(default_factory=dict)
    _seq: int = 0

    async def available_credits(self, owner: str) -> Decimal:
        return self.balances.get(owner, Decimal("0"))

    async def reserve(
        self, owner: str, amount: Decimal, *, task_id: str, ref: str = ""
    ) -> str:
        avail = self.balances.get(owner, Decimal("0"))
        if avail < amount:
            raise RuntimeError("insufficient")
        self.balances[owner] = avail - amount
        self._seq += 1
        hold_id = f"hold_{self._seq}_{task_id}"
        self.holds[hold_id] = (owner, amount)
        return hold_id

    async def settle(
        self, hold_id: str, actual_amount: Decimal, *, ref: str = ""
    ) -> Decimal:
        owner, held = self.holds.pop(hold_id)
        settled = min(held, max(Decimal("0"), actual_amount))
        remainder = held - settled
        self.balances[owner] = self.balances.get(owner, Decimal("0")) + remainder
        return settled

    async def release(self, hold_id: str, *, ref: str = "") -> Decimal:
        owner, held = self.holds.pop(hold_id)
        self.balances[owner] = self.balances.get(owner, Decimal("0")) + held
        return held


@dataclass
class FakeCheckpointSaver:
    saved: dict[str, dict[str, Any]] = field(default_factory=dict)

    async def save_checkpoint(self, task_id: str, state: dict[str, Any]) -> None:
        self.saved[task_id] = dict(state)


@dataclass
class FakeEmitter:
    events: list[tuple[str, EventType, dict[str, Any]]] = field(default_factory=list)

    async def emit(
        self, task_id: str, event_type: EventType, payload: dict[str, Any]
    ) -> None:
        self.events.append((task_id, event_type, payload))


@pytest.mark.asyncio
async def test_billing_flow_reserve_and_settle_releases_remainder() -> None:
    reserve = InMemoryReserve(balances={"user_1": Decimal("100")})
    flow = BillingFlow(reserve)

    handle, start_outcome = await flow.start_task(
        owner="user_1",
        task_id="task_1",
        estimated_credits=Decimal("40"),
    )
    assert handle is not None
    assert start_outcome.status == TaskStatus.running
    assert await reserve.available_credits("user_1") == Decimal("60")

    step_outcome = await flow.record_usage(handle, Decimal("15"))
    assert step_outcome.status == TaskStatus.running

    finish_outcome = await flow.finish_task(handle)
    assert finish_outcome.status == TaskStatus.done
    assert finish_outcome.settled == Decimal("15")
    assert finish_outcome.released == Decimal("25")
    assert await reserve.available_credits("user_1") == Decimal("85")


@pytest.mark.asyncio
async def test_billing_flow_exhausted_mid_task_stops_gracefully() -> None:
    reserve = InMemoryReserve(balances={"user_2": Decimal("30")})
    checkpoints = FakeCheckpointSaver()
    emitter = FakeEmitter()
    flow = BillingFlow(reserve)

    handle, _ = await flow.start_task(
        owner="user_2",
        task_id="task_2",
        estimated_credits=Decimal("30"),
        emitter=emitter,
    )
    assert handle is not None

    ok_step = await flow.record_usage(handle, Decimal("20"), emitter=emitter)
    assert ok_step.status == TaskStatus.running

    # Next step needs 15 more (35 > 30 reserved) -> save checkpoint & stop gracefully.
    stop_outcome = await flow.record_usage(
        handle,
        Decimal("15"),
        checkpoint_saver=checkpoints,
        checkpoint_state={"step": 4, "partial_output": "draft-ok"},
        emitter=emitter,
    )
    assert stop_outcome.status == TaskStatus.waiting_user
    assert stop_outcome.stopped_gracefully is True
    assert stop_outcome.checkpoint_saved is True
    assert stop_outcome.settled == Decimal("20")
    assert stop_outcome.released == Decimal("10")
    assert checkpoints.saved["task_2"] == {"step": 4, "partial_output": "draft-ok"}
    assert await reserve.available_credits("user_2") == Decimal("10")
    assert any(ev[1] == EventType.budget_warning for ev in emitter.events)


@pytest.mark.asyncio
async def test_billing_flow_insufficient_credits_at_start() -> None:
    reserve = InMemoryReserve(balances={"user_3": Decimal("5")})
    emitter = FakeEmitter()
    flow = BillingFlow(reserve)

    handle, outcome = await flow.start_task(
        owner="user_3",
        task_id="task_3",
        estimated_credits=Decimal("20"),
        emitter=emitter,
    )
    assert handle is None
    assert outcome.status == TaskStatus.waiting_user
    assert outcome.stopped_gracefully is True
    assert outcome.reason == "insufficient_credits"
    assert await reserve.available_credits("user_3") == Decimal("5")
