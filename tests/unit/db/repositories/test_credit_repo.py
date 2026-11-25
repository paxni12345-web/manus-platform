"""Unit tests for `packages.db.repositories.credit_repo`.

Verifies 50-way concurrent holds never go negative and settle is idempotent.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models.credit_ledger import CreditLedgerModel
from packages.db.repositories.credit_repo import CreditRepository


@pytest.mark.asyncio
async def test_credit_repo_concurrent_50_holds_never_negative() -> None:
    """50 concurrent holds of 1 credit against 10 credits succeed 10x, fail 40x."""
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: CreditLedgerModel.__table__.create(sync_conn)  # type: ignore[attr-defined]
        )
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            repo = CreditRepository(session)
            await repo.grant("user_1", Decimal("10.00"), ref="initial")
            await session.commit()

        async def _try_hold(idx: int) -> bool:
            async with factory() as session:
                repo = CreditRepository(session)
                try:
                    await repo.hold("user_1", Decimal("1.00"), ref=f"h-{idx}")
                    await session.commit()
                    return True
                except AppError as exc:
                    assert exc.code == ErrorCode.QUOTA_EXCEEDED
                    return False

        results = await asyncio.gather(*(_try_hold(i) for i in range(50)))
        assert sum(results) == 10

        async with factory() as session:
            bal = await CreditRepository(session).balance("user_1")
            assert bal.available == Decimal("0")
            assert bal.held == Decimal("10")
            assert bal.total == Decimal("10")
    finally:
        await close_engine(engine)


@pytest.mark.asyncio
async def test_credit_repo_settle_idempotent_and_release() -> None:
    """Settling the same hold twice is idempotent and leaves exact balance."""
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: CreditLedgerModel.__table__.create(sync_conn)  # type: ignore[attr-defined]
        )
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            repo = CreditRepository(session)
            await repo.grant("owner_a", Decimal("20.00"), ref="topup")
            hold_entry = await repo.hold(
                "owner_a", Decimal("8.00"), task_id="t1", ref="reserve"
            )
            rel1, con1 = await repo.settle(hold_entry.id, Decimal("3.50"))
            rel2, con2 = await repo.settle(hold_entry.id, Decimal("3.50"))
            await session.commit()

            assert rel1.id == rel2.id
            assert con1 is not None and con2 is not None
            assert con1.id == con2.id

            bal = await repo.balance("owner_a")
            assert bal.available == Decimal("16.50")
            assert bal.held == Decimal("0")

            hold2 = await repo.hold("owner_a", Decimal("5.00"), task_id="t2")
            r_a = await repo.release(hold2.id)
            r_b = await repo.release(hold2.id)
            await session.commit()
            assert r_a.id == r_b.id
            bal2 = await repo.balance("owner_a")
            assert bal2.available == Decimal("16.50")
            assert bal2.held == Decimal("0")
    finally:
        await close_engine(engine)
