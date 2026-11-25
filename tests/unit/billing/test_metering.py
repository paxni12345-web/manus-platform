"""Unit tests for `packages.billing.metering`."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.billing.credits import CreditService
from packages.billing.metering import MeteringService, RawUsageEvent
from packages.contracts.billing import MeterKind
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models.credit_ledger import CreditLedgerModel
from packages.db.repositories.credit_repo import CreditRepository


@pytest.mark.asyncio
async def test_metering_sum_matches_usage_ledger_and_deducts() -> None:
    """Metered events sum per task and deduct exact Decimal credits."""
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: CreditLedgerModel.__table__.create(sync_conn)  # type: ignore[attr-defined]
        )
    factory = create_session_factory(engine)
    metering = MeteringService()

    raw_events = [
        RawUsageEvent(
            kind=MeterKind.llm,
            owner="u1",
            task_id="t1",
            model="claude-sonnet-4-6",
            tokens_in=100_000,
            tokens_out=10_000,
        ),
        RawUsageEvent(
            kind=MeterKind.sandbox,
            owner="u1",
            task_id="t1",
            seconds=Decimal("50"),
        ),
        RawUsageEvent(
            kind=MeterKind.tool,
            owner="u1",
            task_id="t1",
            tool="image_gen",
            units=1,
        ),
    ]
    meter_events = [metering.to_meter_event(e) for e in raw_events]
    expected_total = sum((m.total_cost for m in meter_events), Decimal("0"))
    assert metering.sum_by_task(meter_events)["t1"] == expected_total
    assert expected_total == Decimal("60.000000")

    try:
        async with factory() as session:
            credits = CreditService(CreditRepository(session))
            await credits.grant("u1", Decimal("100.00"), ref="seed")
            entries = await metering.meter_and_deduct(credits, raw_events)
            await session.commit()

            assert len(entries) == 1
            assert entries[0].amount == expected_total
            bal = await credits.balance("u1")
            assert bal.available == Decimal("40.000000")
    finally:
        await close_engine(engine)
