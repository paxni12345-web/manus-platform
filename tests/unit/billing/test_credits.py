"""Unit tests for `packages.billing.credits`."""

from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest

from packages.billing.credits import CreditService
from packages.contracts.errors import AppError, ErrorCode
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models.credit_ledger import CreditLedgerModel
from packages.db.repositories.credit_repo import CreditRepository


@pytest.mark.asyncio
async def test_credit_service_concurrent_consume_never_negative() -> None:
    """Concurrent consumes cannot drive balance below zero."""
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: CreditLedgerModel.__table__.create(sync_conn)  # type: ignore[attr-defined]
        )
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            svc = CreditService(CreditRepository(session))
            await svc.grant("u_conc", Decimal("5.00"), reason="welcome")
            await session.commit()

        async def _consume_one(idx: int) -> bool:
            async with factory() as session:
                svc = CreditService(CreditRepository(session))
                try:
                    await svc.consume("u_conc", Decimal("1.00"), reason=f"c-{idx}")
                    await session.commit()
                    return True
                except AppError as exc:
                    assert exc.code == ErrorCode.QUOTA_EXCEEDED
                    return False

        outcomes = await asyncio.gather(*(_consume_one(i) for i in range(20)))
        assert sum(outcomes) == 5

        async with factory() as session:
            svc = CreditService(CreditRepository(session))
            bal = await svc.balance("u_conc")
            assert bal.available == Decimal("0")
            await svc.refund("u_conc", Decimal("2.00"), reason="sys_err")
            await svc.expire("u_conc", Decimal("1.00"), reason="cycle_end")
            await session.commit()
            assert (await svc.balance("u_conc")).available == Decimal("1")
    finally:
        await close_engine(engine)
