"""Unit tests for `packages.billing.reserve`."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest

from packages.billing.credits import CreditService
from packages.billing.reserve import ReserveService
from packages.contracts.common import utc_now
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models.credit_ledger import CreditLedgerModel
from packages.db.repositories.credit_repo import CreditRepository


@pytest.mark.asyncio
async def test_reserve_hold_settle_and_orphan_sweep() -> None:
    """Hold -> settle updates balance; crashed worker holds are swept."""
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: CreditLedgerModel.__table__.create(sync_conn)  # type: ignore[attr-defined]
        )
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            repo = CreditRepository(session)
            credits = CreditService(repo)
            reserve = ReserveService(repo)

            await credits.grant("u1", Decimal("50.00"), ref="init")
            hold1 = await reserve.hold_for_task("u1", "task_1", Decimal("20.00"))
            bal_held = await credits.balance("u1")
            assert bal_held.available == Decimal("30.00")
            assert bal_held.held == Decimal("20.00")

            await reserve.settle_task(hold1.id, Decimal("7.50"))
            bal_settled = await credits.balance("u1")
            assert bal_settled.available == Decimal("42.50")
            assert bal_settled.held == Decimal("0")

            # Simulate worker crash leaving an orphaned hold
            orphan = await reserve.hold_for_task("u1", "task_crashed", Decimal("15.00"))
            future_now = utc_now() + timedelta(hours=2)
            swept = await reserve.sweep_orphaned_holds(
                max_age_seconds=3600, now=future_now
            )
            await session.commit()

            assert swept == [orphan.id]
            bal_after = await credits.balance("u1")
            assert bal_after.available == Decimal("42.50")
            assert bal_after.held == Decimal("0")
    finally:
        await close_engine(engine)
