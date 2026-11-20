"""Chaos tests for transient Redis outages during Pub/Sub streaming and rate limiting.

Callers: Pytest chaos suite (`pytest -m chaos tests/chaos`).
Constraints: Uses FakeRedis outage wrapper + SQLite EventRepository (no live Redis).
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from typing import Any

import fakeredis.aioredis as fakeredis_async
import pytest

from apps.api.middleware.rate_limit import SlidingWindowRateLimiter
from apps.api.services.event_stream import EventStreamService
from packages.contracts.events.base import EventType
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.event_repo import EventRepository
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.user_repo import UserRepository
from packages.db.unit_of_work import UnitOfWork


class _OutageRedisProxy:
    """Wraps FakeRedis to inject ConnectionError outages cleanly."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.down = False

    def __getattr__(self, name: str) -> Any:
        attr = getattr(self._inner, name)
        if not callable(attr):
            return attr

        async def _guarded(*args: Any, **kwargs: Any) -> Any:
            if self.down:
                raise ConnectionError("Simulated Redis outage (30s)")
            return await attr(*args, **kwargs)

        return _guarded


class _DroppingPubSubHandle:
    """PubSub handle simulating socket drop immediately after initial backfill."""

    def __init__(self, *, fail_on_listen: bool) -> None:
        self._fail_on_listen = fail_on_listen

    async def subscribe(self, *channels: str) -> None:
        _ = channels

    async def unsubscribe(self, *channels: str) -> None:
        _ = channels

    async def listen(self) -> AsyncIterator[Mapping[str, Any]]:
        if self._fail_on_listen:
            raise ConnectionError("Redis Pub/Sub socket dropped")
        empty: tuple[Mapping[str, Any], ...] = ()
        for item in empty:
            yield item

    async def aclose(self) -> None:
        return None


class _TogglePubSubSource:
    """PubSub source toggling between live failure and clean recovery."""

    def __init__(self, *, fail_on_listen: bool) -> None:
        self.fail_on_listen = fail_on_listen

    def pubsub(self, **kwargs: Any) -> _DroppingPubSubHandle:
        _ = kwargs
        return _DroppingPubSubHandle(fail_on_listen=self.fail_on_listen)


@pytest.mark.chaos
@pytest.mark.asyncio
async def test_redis_down_rate_limiter_fails_and_recovers_cleanly() -> None:
    redis = fakeredis_async.FakeRedis()
    proxy = _OutageRedisProxy(redis)
    limiter = SlidingWindowRateLimiter(
        proxy, default_limit=2, default_window_seconds=60
    )
    mem_fallback = SlidingWindowRateLimiter(
        None, default_limit=2, default_window_seconds=60
    )

    try:
        res1 = await limiter.check("user:1", now=100.0)
        assert res1.allowed is True and res1.remaining == 1

        proxy.down = True
        with pytest.raises(ConnectionError, match="Simulated Redis outage"):
            await limiter.check("user:1", now=110.0)

        # Standalone memory fallback remains enforcing even while Redis is unreachable.
        assert (await mem_fallback.check("user:1", now=110.0)).allowed is True

        proxy.down = False
        res2 = await limiter.check("user:1", now=131.0)
        res3 = await limiter.check("user:1", now=132.0)
        assert res2.allowed is True and res2.remaining == 0
        assert res3.allowed is False and res3.retry_after_seconds >= 1
    finally:
        await redis.aclose()


@pytest.mark.chaos
@pytest.mark.asyncio
async def test_redis_pubsub_drop_resumes_gaplessly_via_db_backfill() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with UnitOfWork(factory) as uow:
            user = await UserRepository(uow.session).upsert_from_oauth(
                provider="google",
                subject="chaos-rd",
                email="chaos-rd@example.com",
                name="Stream User",
            )
            task = await TaskRepository(uow.session).create(
                user_id=user.id,
                title="Stream resilience",
                prompt="Test reconnect",
            )
            await uow.events.append(
                task_id=task.id,
                event_type=EventType.task_started,
                payload={"mode": "fast"},
            )
            await uow.events.append(
                task_id=task.id,
                event_type=EventType.thought,
                payload={"delta": None, "full": "step 1"},
            )
            task_id = task.id

        source = _TogglePubSubSource(fail_on_listen=True)
        async with factory() as session:
            svc = EventStreamService(EventRepository(session), source)
            seen_seqs: list[int] = []
            with pytest.raises(ConnectionError, match="Pub/Sub socket dropped"):
                async for ev in svc.stream_events(task_id, last_event_id=0):
                    seen_seqs.append(ev.seq)
            assert seen_seqs == [1, 2]

        # During outage, worker still persisted terminal seq=3 into PostgreSQL/SQLite.
        async with UnitOfWork(factory) as uow:
            await uow.events.append(
                task_id=task_id,
                event_type=EventType.task_done,
                payload={"summary": "completed", "deliverables": [], "assumptions": []},
            )

        # Client reconnects with Last-Event-ID=2; DB backfill delivers seq 3 gaplessly.
        source.fail_on_listen = False
        async with factory() as session:
            svc = EventStreamService(EventRepository(session), source)
            replayed = [
                ev.seq async for ev in svc.stream_events(task_id, last_event_id=2)
            ]
            assert replayed == [3]
    finally:
        await close_engine(engine)
