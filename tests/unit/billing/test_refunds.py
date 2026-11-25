"""Unit tests for `packages.billing.refunds`."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.billing.credits import CreditService
from packages.billing.refunds import RefundReason, RefundService
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models.credit_ledger import CreditLedgerModel
from packages.db.repositories.credit_repo import CreditRepository


@pytest.mark.asyncio
async def test_refund_policy_system_failure_vs_user_cancelled() -> None:
    """System failure refunds consumed credits; user cancellation does not."""
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: CreditLedgerModel.__table__.create(sync_conn)  # type: ignore[attr-defined]
        )
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            credits = CreditService(CreditRepository(session))
            refunds = RefundService(credits)

            await credits.grant("u1", Decimal("20.00"), ref="init")
            await credits.consume("u1", Decimal("8.00"), task_id="t_sys")
            await credits.consume("u1", Decimal("5.00"), task_id="t_usr")

            dec_usr, entry_usr = await refunds.process_refund(
                owner="u1",
                task_id="t_usr",
                reason=RefundReason.user_cancelled,
                consumed_credits=Decimal("5.00"),
            )
            assert dec_usr.eligible is False
            assert dec_usr.refundable_amount == Decimal("0")
            assert entry_usr is None

            dec_sys, entry_sys = await refunds.process_refund(
                owner="u1",
                task_id="t_sys",
                reason=RefundReason.system_failure,
                consumed_credits=Decimal("8.00"),
            )
            await session.commit()
            assert dec_sys.eligible is True
            assert dec_sys.refundable_amount == Decimal("8.00")
            assert entry_sys is not None
            assert (await credits.balance("u1")).available == Decimal("15.00")
    finally:
        await close_engine(engine)
