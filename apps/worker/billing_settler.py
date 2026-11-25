"""Background worker for releasing orphaned credit holds and closing metering periods.

Callers: apps.worker.main and worker unit tests.
Constraints: Idempotent hold release and period settlement; exact Decimal math.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Protocol

from packages.contracts.billing import MeterEvent, MeterKind


@dataclass(frozen=True, slots=True)
class OpenHoldRecord:
    """Snapshot of an unsettled credit hold tracked by the store."""

    hold_id: str
    owner: str
    task_id: str
    amount: Decimal
    created_at: datetime


class HoldStorePort(Protocol):
    """Protocol for querying and releasing open credit holds."""

    async def list_open_holds(self) -> list[OpenHoldRecord]:
        """Return all currently open (unsettled) credit holds."""
        ...

    async def release_hold(self, hold_id: str, *, reason: str = "") -> Decimal:
        """Idempotently release an open hold and return the released amount."""
        ...

    async def is_task_active(self, task_id: str) -> bool:
        """Return True if the task still has an active worker heartbeat/lock."""
        ...


class MeteringStorePort(Protocol):
    """Protocol for reading unbilled meter events and recording period settlements."""

    async def list_unbilled_events(self, period: str) -> list[MeterEvent]:
        """Return unbilled MeterEvent records for `period`."""
        ...

    async def record_period_settlement(
        self,
        *,
        period: str,
        owner: str,
        total_credits: Decimal,
        by_kind: dict[MeterKind, Decimal],
        idempotency_key: str,
    ) -> bool:
        """Persist period settlement; return True if new, False if duplicate."""
        ...


@dataclass(frozen=True, slots=True)
class SettlerSweepResult:
    """Summary of a single billing settler sweep."""

    released_hold_ids: tuple[str, ...]
    released_credits: Decimal
    settled_owners: tuple[str, ...]
    settled_credits: Decimal


@dataclass(slots=True)
class BillingSettler:
    """Reclaims orphaned holds from dead workers and closes metering periods."""

    hold_store: HoldStorePort
    metering_store: MeteringStorePort | None = None
    hold_ttl_seconds: int = 1800
    _settled_periods: set[str] = field(default_factory=set)

    async def sweep_orphaned_holds(
        self, *, now: datetime | None = None
    ) -> tuple[tuple[str, ...], Decimal]:
        """Release holds older than TTL whose tasks are no longer active."""
        current = now or datetime.now(UTC)
        cutoff = current - timedelta(seconds=self.hold_ttl_seconds)
        released_ids: list[str] = []
        released_total = Decimal("0")

        for hold in await self.hold_store.list_open_holds():
            if hold.created_at > cutoff:
                continue
            if await self.hold_store.is_task_active(hold.task_id):
                continue
            amount = await self.hold_store.release_hold(
                hold.hold_id, reason="orphan_hold_ttl_expired"
            )
            if amount > Decimal("0"):
                released_ids.append(hold.hold_id)
                released_total += amount

        return tuple(released_ids), released_total

    async def close_metering_period(
        self, period: str
    ) -> tuple[tuple[str, ...], Decimal]:
        """Aggregate and settle unbilled MeterEvent totals per owner idempotently."""
        if self.metering_store is None:
            return (), Decimal("0")

        events = await self.metering_store.list_unbilled_events(period)
        totals: dict[str, Decimal] = defaultdict(Decimal)
        by_owner_kind: dict[str, dict[MeterKind, Decimal]] = defaultdict(
            lambda: defaultdict(Decimal)
        )
        for ev in events:
            cost = ev.total_cost
            if cost <= Decimal("0") or not ev.owner:
                continue
            totals[ev.owner] += cost
            by_owner_kind[ev.owner][ev.kind] += cost

        settled_owners: list[str] = []
        settled_total = Decimal("0")
        for owner, total_cost in sorted(totals.items()):
            idem_key = f"meter:{period}:{owner}"
            if idem_key in self._settled_periods:
                continue
            applied = await self.metering_store.record_period_settlement(
                period=period,
                owner=owner,
                total_credits=total_cost,
                by_kind=dict(by_owner_kind[owner]),
                idempotency_key=idem_key,
            )
            self._settled_periods.add(idem_key)
            if applied:
                settled_owners.append(owner)
                settled_total += total_cost

        return tuple(settled_owners), settled_total

    async def run_once(
        self, *, period: str | None = None, now: datetime | None = None
    ) -> SettlerSweepResult:
        """Execute one orphan-hold sweep and optional period metering close."""
        rel_ids, rel_total = await self.sweep_orphaned_holds(now=now)
        owners, settled_total = (
            await self.close_metering_period(period)
            if period is not None
            else ((), Decimal("0"))
        )
        return SettlerSweepResult(
            released_hold_ids=rel_ids,
            released_credits=rel_total,
            settled_owners=owners,
            settled_credits=settled_total,
        )


__all__ = [
    "BillingSettler",
    "HoldStorePort",
    "MeteringStorePort",
    "OpenHoldRecord",
    "SettlerSweepResult",
]
