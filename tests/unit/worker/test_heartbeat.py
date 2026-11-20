"""Unit tests for apps.worker.heartbeat periodic DB updates and clean stop."""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from apps.worker.heartbeat import TaskHeartbeat
from packages.db.base import Base
from packages.db.models import TaskModel, UserModel
from packages.db.unit_of_work import UnitOfWork


async def _make_db(db_path: Path) -> tuple[Any, Any]:
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    return engine, lambda: UnitOfWork(session_factory=sf)


async def test_heartbeat_updates_db_and_stops_cleanly(tmp_path: Path) -> None:
    """Periodic heartbeats persist last_heartbeat_at and stop cleanly on exit."""
    engine, uow_fn = await _make_db(tmp_path / "hb.db")
    try:
        async with uow_fn() as uow:
            uow.session.add(UserModel(id="usr_hb1", email="hb@example.com", name="HB"))
            uow.session.add(
                TaskModel(
                    id="tsk_hb1",
                    user_id="usr_hb1",
                    title="HB task",
                    prompt="run",
                    status="running",
                )
            )
        hb = TaskHeartbeat("tsk_hb1", interval_seconds=0.02, uow_factory=uow_fn)
        async with hb:
            await asyncio.sleep(0.09)
            active_now: bool = hb.is_running
            assert active_now
            assert hb.beat_count >= 2
            assert hb.last_beat_at is not None

        stopped_beats = hb.beat_count
        active_after: bool = hb.is_running
        assert not active_after
        await asyncio.sleep(0.06)
        assert hb.beat_count == stopped_beats

        async with uow_fn() as uow:
            row = await uow.tasks.get("tsk_hb1")
            assert row is not None
            assert row.last_heartbeat_at is not None
    finally:
        await engine.dispose()


async def test_heartbeat_tolerates_transient_errors_and_resets() -> None:
    """Transient DB failures are reported via on_error without killing the loop."""
    calls = 0
    errors: list[Exception] = []

    async def flaky_touch(_task_id: str, _now: datetime) -> bool:
        nonlocal calls
        calls += 1
        if calls <= 2:
            raise RuntimeError("db blip")
        return True

    hb = TaskHeartbeat(
        "tsk_hb2",
        interval_seconds=0.015,
        touch_fn=flaky_touch,
        on_error=errors.append,
    )
    async with hb:
        await asyncio.sleep(0.07)

    assert len(errors) == 2
    assert hb.beat_count >= 1
    assert hb.consecutive_failures == 0


def test_heartbeat_validates_inputs() -> None:
    """Empty task_id and non-positive interval_seconds raise ValueError."""
    with pytest.raises(ValueError, match="task_id"):
        TaskHeartbeat("  ")
    with pytest.raises(ValueError, match="interval_seconds"):
        TaskHeartbeat("tsk_hb3", interval_seconds=0.0)
