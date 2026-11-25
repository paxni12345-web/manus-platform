"""Integration tests for concurrent credit hold/settle/release and crash recovery."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from apps.worker.billing_settler import BillingSettler, OpenHoldRecord
from packages.agent_core.integration.billing_flow import BillingFlow
from packages.contracts.billing import LedgerEntry, LedgerKind, net_ledger_delta
from packages.contracts.task import TaskStatus


class AsyncLedgerReserve:
    """Thread/task-safe in-memory ledger & hold store using asyncio.Lock."""

    def __init__(self, initial_grants: dict[str, Decimal]) -> None:
        self._lock = asyncio.Lock()
        self.entries: list[LedgerEntry] = [
            LedgerEntry(owner=owner, kind=LedgerKind.grant, amount=amt, ref="seed")
            for owner, amt in initial_grants.items()
        ]
        self.open_holds: dict[str, OpenHoldRecord] = {}
        self.active_tasks: set[str] = set()
        self._seq = 0

    async def available_credits(self, owner: str) -> Decimal:
        async with self._lock:
            return net_ledger_delta([e for e in self.entries if e.owner == owner])

    async def reserve(
        self, owner: str, amount: Decimal, *, task_id: str, ref: str = ""
    ) -> str:
        async with self._lock:
            avail = net_ledger_delta([e for e in self.entries if e.owner == owner])
            if avail < amount:
                raise RuntimeError(f"Insufficient credits: {avail} < {amount}")
            self._seq += 1
            hold_id = f"hold_{self._seq}"
            self.entries.append(
                LedgerEntry(
                    owner=owner,
                    kind=LedgerKind.hold,
                    amount=amount,
                    task_id=task_id,
                    ref=f"hold:{hold_id}",
                )
            )
            self.open_holds[hold_id] = OpenHoldRecord(
                hold_id=hold_id,
                owner=owner,
                task_id=task_id,
                amount=amount,
                created_at=datetime.now(UTC) - timedelta(hours=1),
            )
            return hold_id

    async def settle(
        self, hold_id: str, actual_amount: Decimal, *, ref: str = ""
    ) -> Decimal:
        async with self._lock:
            rec = self.open_holds.pop(hold_id, None)
            if rec is None:
                return Decimal("0")
            settled = min(rec.amount, max(Decimal("0"), actual_amount))
            remainder = rec.amount - settled
            # Release full hold, then consume actual_amount for clean ledger accounting
            self.entries.append(
                LedgerEntry(
                    owner=rec.owner,
                    kind=LedgerKind.release,
                    amount=rec.amount,
                    task_id=rec.task_id,
                    ref=f"hold:{hold_id}:settle_release",
                )
            )
            if settled > Decimal("0"):
                self.entries.append(
                    LedgerEntry(
                        owner=rec.owner,
                        kind=LedgerKind.consume,
                        amount=settled,
                        task_id=rec.task_id,
                        ref=f"hold:{hold_id}:consume",
                    )
                )
            _ = remainder
            return settled

    async def release(self, hold_id: str, *, ref: str = "") -> Decimal:
        return await self.release_hold(hold_id, reason=ref)

    async def list_open_holds(self) -> list[OpenHoldRecord]:
        async with self._lock:
            return list(self.open_holds.values())

    async def release_hold(self, hold_id: str, *, reason: str = "") -> Decimal:
        async with self._lock:
            rec = self.open_holds.pop(hold_id, None)
            if rec is None:
                return Decimal("0")
            self.entries.append(
                LedgerEntry(
                    owner=rec.owner,
                    kind=LedgerKind.release,
                    amount=rec.amount,
                    task_id=rec.task_id,
                    ref=f"hold:{hold_id}:{reason}",
                )
            )
            return rec.amount

    async def is_task_active(self, task_id: str) -> bool:
        return task_id in self.active_tasks


@pytest.mark.asyncio
async def test_concurrent_hold_settle_never_overdraws_and_recovers_dead_worker() -> (
    None
):
    store = AsyncLedgerReserve({"owner_1": Decimal("100.00")})
    flow = BillingFlow(store)

    async def run_worker(idx: int, estimate: Decimal, actual: Decimal) -> TaskStatus:
        tid = f"task_{idx}"
        store.active_tasks.add(tid)
        handle, start = await flow.start_task(
            owner="owner_1", task_id=tid, estimated_credits=estimate
        )
        if handle is None:
            store.active_tasks.discard(tid)
            return start.status
        await asyncio.sleep(0)
        if idx == 0:
            # Simulate worker crash: task_0 dies without settling
            store.active_tasks.discard(tid)
            return TaskStatus.failed
        await flow.record_usage(handle, actual)
        res = await flow.finish_task(handle, actual_credits=actual)
        store.active_tasks.discard(tid)
        return res.status

    statuses = await asyncio.gather(
        run_worker(0, Decimal("30.00"), Decimal("10.00")),  # crashes, leaves 30 held
        run_worker(1, Decimal("30.00"), Decimal("12.00")),  # settles 12, releases 18
        run_worker(2, Decimal("30.00"), Decimal("8.00")),  # settles 8, releases 22
        run_worker(
            3, Decimal("30.00"), Decimal("5.00")
        ),  # blocked or succeeds depending on schedule
    )
    assert statuses.count(TaskStatus.done) >= 2
    assert await store.available_credits("owner_1") >= Decimal("0")

    # Settler reclaims crashed worker's orphaned hold
    settler = BillingSettler(hold_store=store, hold_ttl_seconds=60)
    sweep = await settler.run_once(now=datetime.now(UTC))
    assert len(sweep.released_hold_ids) == 1
    assert sweep.released_credits == Decimal("30.00")

    final_avail = await store.available_credits("owner_1")
    # Only task_1 (12) + task_2 (8) (+ maybe task_3 (5)) consumed;
    # crashed task_0 consumed 0.
    expected_consumed = Decimal("20.00") + (
        Decimal("5.00") if statuses[3] == TaskStatus.done else Decimal("0")
    )
    assert final_avail == Decimal("100.00") - expected_consumed
