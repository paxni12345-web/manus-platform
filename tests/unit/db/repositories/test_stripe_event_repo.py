"""Unit tests for `packages.db.repositories.stripe_event_repo`.

Verifies duplicate Stripe event IDs are rejected atomically by claim().
"""

from __future__ import annotations

import pytest

from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models.stripe_event import StripeEventModel
from packages.db.repositories.stripe_event_repo import StripeEventRepository


@pytest.mark.asyncio
async def test_stripe_event_repo_duplicate_event_skipped() -> None:
    """First claim returns True; duplicate claim returns False without failing."""
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: StripeEventModel.__table__.create(sync_conn)  # type: ignore[attr-defined]
        )
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            repo = StripeEventRepository(session)
            assert await repo.claim("evt_123", "invoice.paid") is True
            assert await repo.claim("evt_123", "invoice.paid") is False
            assert await repo.is_processed("evt_123") is False
            await repo.mark_processed("evt_123")
            await session.commit()
            assert await repo.is_processed("evt_123") is True
    finally:
        await close_engine(engine)
