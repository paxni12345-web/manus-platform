"""Integration tests for strict monotonic event ordering and deduplicated delivery.

Callers: Pytest B20 integration suite (`pytest tests/integration/`).
Constraints: Tests concurrent EventRepo appends + out-of-order Pub/Sub gap fill.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Mapping
from pathlib import Path
from typing import Any

import pytest

from apps.api.services.event_stream import EventStreamService
from packages.contracts.common import EventId, TaskId, new_ulid, utc_now
from packages.contracts.events.base import EventType
from packages.contracts.events.lifecycle import TaskDone, TaskDoneEvent
from packages.db.base import Base
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.repositories.event_repo import EventRepository
from packages.db.unit_of_work import UnitOfWork
from tests.fixtures.factories import make_task_model, make_user_model, persist_model


class _ScriptedPubSubHandle:
    """In-memory Pub/Sub handle emitting pre-scripted JSON event frames."""

    def __init__(self, messages: list[dict[str, Any]]) -> None:
        self._messages = messages

    async def subscribe(self, *channels: str) -> None:
        _ = channels

    async def unsubscribe(self, *channels: str) -> None:
        _ = channels

    async def listen(self) -> AsyncIterator[Mapping[str, Any]]:
        for msg in self._messages:
            await asyncio.sleep(0)
            yield msg

    async def aclose(self) -> None:
        return None


class _ScriptedPubSubSource:
    """AsyncPubSubSource yielding scripted Pub/Sub payloads."""

    def __init__(self, messages: list[dict[str, Any]]) -> None:
        self._messages = messages

    def pubsub(self, **kwargs: Any) -> _ScriptedPubSubHandle:
        _ = kwargs
        return _ScriptedPubSubHandle(self._messages)


def _uow_factory(factory: Any) -> Any:
    return lambda: UnitOfWork(session_factory=factory, autocommit=True)


@pytest.mark.asyncio
async def test_concurrent_event_appends_and_out_of_order_pubsub_preserve_seq(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "event_ordering.db"
    engine = create_db_engine(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = create_session_factory(engine)
    uow_factory = _uow_factory(session_factory)

    try:
        async with uow_factory() as uow:
            user = make_user_model(
                id="01ARZ3NDEKTSV4RRFFQ69G5FD1",
                email="order@example.com",
            )
            await persist_model(uow.session, user)
            task = make_task_model(
                id="01ARZ3NDEKTSV4RRFFQ69G5FD2",
                user_id=user.id,
                status="running",
            )
            await persist_model(uow.session, task)
            task_id = task.id

        async def _emit_batch(worker_idx: int) -> None:
            for step in range(5):
                async with uow_factory() as uow:
                    await uow.events.append(
                        task_id=task_id,
                        event_type=EventType.thought,
                        payload={"delta": None, "full": f"w{worker_idx}-s{step}"},
                    )

        # 3 concurrent writers emit 15 events without gaps or duplicate seq numbers.
        await asyncio.gather(_emit_batch(1), _emit_batch(2), _emit_batch(3))

        # Verify persisted DB sequence is strictly 1..15, then add terminal seq=16.
        async with uow_factory() as uow:
            stored = await uow.events.list_since(task_id, since_seq=0, limit=50)
            assert [row.seq for row in stored] == list(range(1, 16))
            done_row = await uow.events.append(
                task_id=task_id,
                event_type=EventType.task_done,
                payload={"summary": "ordered", "deliverables": [], "assumptions": []},
            )
            assert done_row.seq == 16

        # Simulate client at seq=10 while Pub/Sub skips 11..15 and jumps to 16
        # (including a stale duplicate seq=9 that must be ignored).
        stale_ev = TaskDoneEvent(
            id=EventId(new_ulid()),
            task_id=TaskId(task_id),
            seq=9,
            ts=utc_now(),
            payload=TaskDone(summary="stale"),
        )
        jump_ev = TaskDoneEvent(
            id=EventId(new_ulid()),
            task_id=TaskId(task_id),
            seq=16,
            ts=utc_now(),
            payload=TaskDone(summary="ordered"),
        )
        source = _ScriptedPubSubSource(
            [
                {"type": "message", "data": stale_ev.model_dump_json()},
                {"type": "message", "data": jump_ev.model_dump_json()},
            ]
        )

        # Override EventRepository limit to test paginated backfill + live merge via DB.
        async with session_factory() as session:
            svc = EventStreamService(
                EventRepository(session),
                source,
                backfill_batch_size=3,
            )
            streamed = [
                ev.seq
                async for ev in svc.stream_events(
                    task_id, last_event_id=10, stop_on_terminal=True
                )
            ]
            assert streamed == [11, 12, 13, 14, 15, 16]
    finally:
        await close_engine(engine)
