"""Unit tests for `packages.db.repositories.usage_repo`.

Callers: Pytest B03 unit test suite.
Constraints: Verifies Decimal sums, float rejection, monthly bounds, and breakdowns.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import cast

import pytest

from packages.contracts.common import TaskId, UserId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.usage import UsageKind, UsageRecord
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.usage_repo import UsageRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_usage_repo_decimal_sums_month_boundaries_and_breakdown() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            user = await UserRepository(session).upsert_from_oauth(
                provider="google",
                subject="usage-sub",
                email="usage@example.com",
                name="Metered User",
            )
            task1 = await TaskRepository(session).create(
                user_id=user.id,
                title="Task Jan",
                prompt="One",
            )
            task2 = await TaskRepository(session).create(
                user_id=user.id,
                title="Task Feb",
                prompt="Two",
            )
            repo = UsageRepository(session)

            with pytest.raises(AppError) as float_err:
                await repo.record(
                    user_id=user.id,
                    task_id=task1.id,
                    amount_usd=cast(Decimal, 0.1),
                )
            assert float_err.value.code == ErrorCode.VALIDATION_ERROR

            await repo.record(
                user_id=user.id,
                task_id=task1.id,
                amount_usd=Decimal("0.100001"),
                kind=UsageKind.llm,
                model="claude-sonnet",
                tokens_in=100,
                tokens_out=50,
                created_at=datetime(2026, 1, 31, 23, 59, 59, tzinfo=UTC),
            )
            await repo.record(
                user_id=user.id,
                task_id=task1.id,
                amount_usd=Decimal("0.200002"),
                kind=UsageKind.tool,
                tool="web_search",
                created_at=datetime(2026, 2, 1, 0, 0, 0, tzinfo=UTC),
            )
            await repo.record_usage(
                UsageRecord(
                    user_id=UserId(user.id),
                    task_id=TaskId(task2.id),
                    kind=UsageKind.llm,
                    model="gpt-5",
                    tokens_in=200,
                    tokens_out=80,
                    cost_usd=Decimal("0.500000"),
                    created_at=datetime(2026, 2, 15, 12, 0, 0, tzinfo=UTC),
                )
            )
            await session.commit()

            jan_sum = await repo.sum_month(user.id, year=2026, month=1)
            feb_sum = await repo.sum_month(user.id, year=2026, month=2)
            task1_sum = await repo.sum_task(task1.id)
            breakdown = await repo.breakdown_task(task1.id)

            assert jan_sum == Decimal("0.100001")
            assert feb_sum == Decimal("0.700002")
            assert task1_sum == Decimal("0.300003")
            assert breakdown.total_usd == Decimal("0.300003")
            assert breakdown.per_model["claude-sonnet"] == Decimal("0.100001")
            assert breakdown.per_tool["web_search"] == Decimal("0.200002")
            assert breakdown.total_tokens_in == 100
            assert breakdown.total_tokens_out == 50
    finally:
        await close_engine(engine)
