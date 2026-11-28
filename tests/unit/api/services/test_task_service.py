"""Unit tests for apps.api.services.task_service transaction and lifecycle logic."""

from __future__ import annotations

from collections.abc import AsyncIterator
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from apps.api.services.quota_service import PlanQuotaSpec, QuotaService
from apps.api.services.task_queue_publisher import TaskQueuePublisher
from apps.api.services.task_service import TaskService
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.task import CreateTaskRequest, TaskBudget, TaskMode, TaskStatus
from packages.db import Base
from packages.db.models.event import EventModel
from packages.db.models.message import MessageModel
from packages.db.models.task import TaskModel
from packages.db.models.user import UserModel
from packages.db.unit_of_work import UnitOfWork


@pytest.fixture
async def uow_factory() -> AsyncIterator[async_sessionmaker[Any]]:
    """Build isolated in-memory SQLite sessionmaker seeded with two users."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as seed:
        seed.add_all(
            [
                UserModel(
                    id="usr_01OWNER0000000000000001",
                    email="owner@example.com",
                    name="Owner",
                ),
                UserModel(
                    id="usr_01OTHER0000000000000002",
                    email="other@example.com",
                    name="Other",
                ),
            ]
        )
        await seed.commit()
    try:
        yield factory
    finally:
        await engine.dispose()


async def test_create_task_commits_task_message_and_stream_outbox(
    uow_factory: async_sessionmaker[Any],
    fake_redis: Any,
) -> None:
    """Task row, initial user message, and Redis Stream entry stay consistent."""
    service = TaskService(quota_service=QuotaService(redis_client=fake_redis))
    publisher = TaskQueuePublisher(fake_redis)
    req = CreateTaskRequest(
        prompt="Research solar pricing trends\nand summarize in CSV",
        mode=TaskMode.deep,
        budget=TaskBudget(max_usd=Decimal("1.50"), max_steps=40, max_seconds=600),
    )

    async with UnitOfWork(session_factory=uow_factory) as uow:
        created = await service.create_task(
            uow,
            publisher,
            user_id="usr_01OWNER0000000000000001",
            request=req,
            plan_id="free",
        )

    assert created.status == TaskStatus.queued
    assert created.title == "Research solar pricing trends"

    async with UnitOfWork(session_factory=uow_factory, autocommit=False) as check_uow:
        task_row = await check_uow.tasks.get(str(created.id))
        msgs = await check_uow.messages.list_for_task(str(created.id))
        assert task_row is not None
        assert len(msgs) == 1
        assert msgs[0].content == req.prompt

    entries = await fake_redis.xrange(publisher.stream_key)
    assert len(entries) == 1
    assert str(created.id) in entries[0][1]["envelope"]


async def test_create_task_commits_before_enqueue(
    uow_factory: async_sessionmaker[Any],
    fake_redis: Any,
) -> None:
    """Task row must be visible to an independent DB session during enqueue."""
    seen_in_db: list[bool] = []

    class _SpyPublisher(TaskQueuePublisher):
        async def enqueue_task_run(
            self, task_id: Any, *args: Any, **kwargs: Any
        ) -> Any:
            async with UnitOfWork(
                session_factory=uow_factory, autocommit=False
            ) as other_uow:
                seen_in_db.append(
                    await other_uow.tasks.get(str(task_id)) is not None
                )
            return await super().enqueue_task_run(task_id, *args, **kwargs)

    service = TaskService(quota_service=QuotaService(redis_client=fake_redis))
    async with UnitOfWork(session_factory=uow_factory) as uow:
        await service.create_task(
            uow,
            _SpyPublisher(fake_redis),
            user_id="usr_01OWNER0000000000000001",
            request=CreateTaskRequest(prompt="Visible before enqueue"),
            plan_id="free",
        )
    assert seen_in_db == [True]


async def test_create_task_rolls_back_db_when_enqueue_fails(
    uow_factory: async_sessionmaker[Any],
    fake_redis: Any,
) -> None:
    """Outbox consistency: enqueue failure rolls back task and user message."""

    class _FailingPublisher(TaskQueuePublisher):
        async def enqueue_task_run(self, *args: Any, **kwargs: Any) -> Any:
            raise ConnectionError("redis stream unavailable")

    service = TaskService()
    req = CreateTaskRequest(prompt="Must roll back cleanly")

    with pytest.raises(ConnectionError):
        async with UnitOfWork(session_factory=uow_factory) as uow:
            await service.create_task(
                uow,
                _FailingPublisher(fake_redis),
                user_id="usr_01OWNER0000000000000001",
                request=req,
            )

    async with UnitOfWork(session_factory=uow_factory, autocommit=False) as check_uow:
        tasks = (await check_uow.session.execute(select(TaskModel))).scalars().all()
        msgs = (await check_uow.session.execute(select(MessageModel))).scalars().all()
        assert tasks == []
        assert msgs == []


async def test_create_task_rejects_quota_violation_without_side_effects(
    uow_factory: async_sessionmaker[Any],
    fake_redis: Any,
) -> None:
    """Over-budget task fails quota check before creating DB or queue records."""
    tight_quota = QuotaService(
        plan_quotas={
            "free": PlanQuotaSpec(
                plan_id="free",
                monthly_limit_usd=Decimal("0.50"),
                max_concurrent_tasks=1,
                max_upload_bytes=1024,
            )
        }
    )
    service = TaskService(quota_service=tight_quota)
    publisher = TaskQueuePublisher(fake_redis)

    with pytest.raises(AppError) as exc_info:
        async with UnitOfWork(session_factory=uow_factory) as uow:
            await service.create_task(
                uow,
                publisher,
                user_id="usr_01OWNER0000000000000001",
                plan_id="free",
                request=CreateTaskRequest(
                    prompt="Expensive run",
                    budget=TaskBudget(max_usd=Decimal("2.00")),
                ),
            )
    assert exc_info.value.code == ErrorCode.QUOTA_EXCEEDED
    assert await fake_redis.xlen(publisher.stream_key) == 0


async def test_cancel_and_owner_scoping(
    uow_factory: async_sessionmaker[Any],
    fake_redis: Any,
) -> None:
    """Owner can cancel queued task (recording event + stream); others get 404."""
    service = TaskService()
    publisher = TaskQueuePublisher(fake_redis)

    async with UnitOfWork(session_factory=uow_factory) as uow:
        created = await service.create_task(
            uow,
            publisher,
            user_id="usr_01OWNER0000000000000001",
            request=CreateTaskRequest(prompt="Cancelable task"),
        )

    with pytest.raises(AppError) as not_found_err:
        async with UnitOfWork(session_factory=uow_factory) as uow:
            await service.get_task_detail(
                uow,
                task_id=str(created.id),
                user_id="usr_01OTHER0000000000000002",
            )
    assert not_found_err.value.code == ErrorCode.NOT_FOUND_TASK

    async with UnitOfWork(session_factory=uow_factory) as uow:
        cancelled = await service.cancel_task(
            uow,
            publisher,
            task_id=str(created.id),
            user_id="usr_01OWNER0000000000000001",
            redis_client=fake_redis,
        )
    assert cancelled.status == TaskStatus.cancelled

    async with UnitOfWork(session_factory=uow_factory, autocommit=False) as check_uow:
        events = (await check_uow.session.execute(select(EventModel))).scalars().all()
        assert [ev.type for ev in events] == [EventType.task_cancelled.value]
