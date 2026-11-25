"""Usage metering: converts usage events into MeterEvents and deducts credits.

Callers: Billing worker, agent_core integration, and metering unit tests.
Constraints: Strict Decimal arithmetic; aggregates per task; matches usage_ledger.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from packages.billing.credits import CreditService
from packages.billing.pricing import PriceBook
from packages.contracts.billing import LedgerEntry, MeterEvent, MeterKind


@dataclass(frozen=True, slots=True)
class RawUsageEvent:
    """Raw resource consumption event prior to credit pricing."""

    kind: MeterKind
    owner: str
    task_id: str | None = None
    model: str | None = None
    tool: str | None = None
    tokens_in: int = 0
    tokens_out: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    seconds: Decimal = Decimal("0")
    units: int = 1
    ref: str = ""


class MeteringService:
    """Converts raw usage events to MeterEvents and deducts credits per task."""

    def __init__(self, price_book: PriceBook | None = None) -> None:
        self.price_book = price_book or PriceBook()

    def to_meter_event(self, event: RawUsageEvent) -> MeterEvent:
        """Price a RawUsageEvent into a canonical MeterEvent."""
        if event.kind == MeterKind.llm:
            cost = self.price_book.llm_credits(
                event.model or "",
                tokens_in=event.tokens_in,
                tokens_out=event.tokens_out,
                cache_read_tokens=event.cache_read_tokens,
                cache_write_tokens=event.cache_write_tokens,
            )
            return MeterEvent(
                kind=MeterKind.llm,
                qty=Decimal("1"),
                unit_cost=cost,
                task_id=event.task_id,
                owner=event.owner,
                ref=event.ref,
            )
        if event.kind == MeterKind.sandbox:
            unit_cost = self.price_book.sandbox_credits(Decimal("1"))
            return MeterEvent(
                kind=MeterKind.sandbox,
                qty=event.seconds,
                unit_cost=unit_cost,
                task_id=event.task_id,
                owner=event.owner,
                ref=event.ref,
            )
        unit_cost = self.price_book.tool_credits(event.tool or "", units=1)
        return MeterEvent(
            kind=MeterKind.tool,
            qty=Decimal(event.units),
            unit_cost=unit_cost,
            task_id=event.task_id,
            owner=event.owner,
            ref=event.ref,
        )

    def sum_by_task(self, events: Sequence[MeterEvent]) -> dict[str, Decimal]:
        """Aggregate exact total Decimal credits per task_id."""
        totals: dict[str, Decimal] = {}
        for ev in events:
            key = ev.task_id or ""
            totals[key] = totals.get(key, Decimal("0")) + ev.total_cost
        return totals

    async def meter_and_deduct(
        self,
        credit_service: CreditService,
        events: Sequence[RawUsageEvent],
    ) -> list[LedgerEntry]:
        """Convert raw events to MeterEvents and consume summed credits."""
        meter_events = [self.to_meter_event(e) for e in events]
        grouped: dict[tuple[str, str | None], Decimal] = {}
        for me in meter_events:
            if me.total_cost <= Decimal("0"):
                continue
            key = (me.owner, me.task_id)
            grouped[key] = grouped.get(key, Decimal("0")) + me.total_cost

        entries: list[LedgerEntry] = []
        for (owner, task_id), total in grouped.items():
            entry = await credit_service.consume(
                owner,
                total,
                task_id=task_id,
                ref=f"meter:{task_id or 'unscoped'}",
            )
            entries.append(entry)
        return entries


__all__ = ["MeteringService", "RawUsageEvent"]
