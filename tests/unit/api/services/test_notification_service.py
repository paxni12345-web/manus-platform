"""Unit tests for NotificationService templates and idempotency deduplication."""

from __future__ import annotations

import fakeredis.aioredis
import pytest

from apps.api.services.notification_service import (
    InMemoryNotificationTransport,
    NotificationService,
)


@pytest.mark.asyncio
async def test_notification_service_deduplicates_repeated_triggers() -> None:
    redis = fakeredis.aioredis.FakeRedis()
    transport = InMemoryNotificationTransport()
    svc = NotificationService(
        redis_client=redis,
        transport=transport,
        default_channels=("in_app", "email"),
    )

    first = await svc.notify(
        user_id="usr_1",
        task_id="tsk_1",
        trigger="ask_user",
        task_title="วิเคราะห์งบการเงิน",
        locale="th",
        idempotency_key="evt_ask_101",
    )
    assert first.deduplicated is False
    assert first.delivered_channels == ("in_app", "email")
    assert len(transport.sent) == 2
    assert "วิเคราะห์งบการเงิน" in first.message.body

    # Duplicate event with the same idempotency_key must not re-send.
    second = await svc.notify(
        user_id="usr_1",
        task_id="tsk_1",
        trigger="ask_user",
        task_title="วิเคราะห์งบการเงิน",
        locale="th",
        idempotency_key="evt_ask_101",
    )
    assert second.deduplicated is True
    assert second.delivered_channels == ()
    assert second.notification_id == first.notification_id
    assert len(transport.sent) == 2

    # Distinct trigger (task_done) with English locale dispatches normally.
    done_res = await svc.notify(
        user_id="usr_1",
        task_id="tsk_1",
        trigger="task_done",
        task_title="Financial Report",
        locale="en",
    )
    assert done_res.deduplicated is False
    assert done_res.message.title == "Task completed"
    assert len(transport.sent) == 4
    await redis.aclose()


@pytest.mark.asyncio
async def test_in_memory_deduplication_without_redis() -> None:
    transport = InMemoryNotificationTransport()
    svc = NotificationService(
        redis_client=None, transport=transport, default_channels=("web_push",)
    )

    r1 = await svc.notify(
        user_id="usr_2",
        task_id="tsk_9",
        trigger="task_failed",
        detail="Sandbox timed out",
    )
    r2 = await svc.notify(
        user_id="usr_2",
        task_id="tsk_9",
        trigger="task_failed",
        detail="Sandbox timed out",
    )
    assert r1.deduplicated is False
    assert r2.deduplicated is True
    assert len(transport.sent) == 1
