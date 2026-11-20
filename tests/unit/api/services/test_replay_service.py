"""Unit tests for apps.api.services.replay_service seq ordering and frames."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest

from apps.api.services.replay_service import ReplayService
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.events.base import EventType


class _FakeTaskRepo:
    def __init__(self, task: Any) -> None:
        self._task = task

    async def get_for_user(self, task_id: str, user_id: str) -> Any:
        if (
            self._task
            and str(self._task.id) == task_id
            and self._task.user_id == user_id
        ):
            return self._task
        return None


class _FakeEventRepo:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    async def list_since(
        self, task_id: str, since_seq: int = 0, limit: int = 200
    ) -> list[Any]:
        matching = [
            row for row in self._rows if row.task_id == task_id and row.seq > since_seq
        ]
        matching.sort(key=lambda r: r.seq)
        return matching[:limit]


class _FakeFileRepo:
    def __init__(self, files: list[Any]) -> None:
        self._files = files

    async def list_by_task(
        self, task_id: str, *, latest_only: bool = True
    ) -> list[Any]:
        _ = latest_only
        return [f for f in self._files if f.task_id == task_id]


def _make_event_row(
    seq: int,
    ev_type: EventType,
    payload: dict[str, Any],
    *,
    task_id: str = "tsk_01REPLAY00000000000001",
) -> Any:
    return SimpleNamespace(
        id=f"evt_01TEST00000000000000{seq:02d}",
        task_id=task_id,
        seq=seq,
        type=ev_type.value,
        payload=payload,
        created_at=datetime(2026, 1, 1, 0, 0, seq, tzinfo=UTC),
    )


async def test_replay_orders_events_by_seq_and_indexes_frames() -> None:
    """Replay paginates across batches, deduplicates seq, and indexes frames."""
    task_id = "tsk_01REPLAY00000000000001"
    user_id = "usr_01OWNER000000000000001"
    task_row = SimpleNamespace(
        id=task_id,
        user_id=user_id,
        title="Replay Demo",
        mode="fast",
        status="done",
        spent_usd="0.12",
        created_at=datetime(2026, 1, 1, 0, 0, 0, tzinfo=UTC),
        finished_at=datetime(2026, 1, 1, 0, 1, 0, tzinfo=UTC),
    )
    rows = [
        _make_event_row(
            3,
            EventType.browser_frame,
            {"image_ref": "s3://f3", "url": "https://a.test", "title": "Page A"},
        ),
        _make_event_row(1, EventType.task_started, {"sandbox_id": "sbx_1"}),
        _make_event_row(4, EventType.task_done, {"summary": "Finished"}),
        _make_event_row(
            2,
            EventType.browser_frame,
            {"image_ref": "s3://f2", "url": "https://b.test", "title": "Page B"},
        ),
        _make_event_row(
            2,
            EventType.browser_frame,
            {"image_ref": "s3://dup", "url": "https://dup.test"},
        ),
    ]
    files = [
        SimpleNamespace(
            id="fil_01TEST0000000000000001",
            task_id=task_id,
            path="report.md",
            mime="text/markdown",
            size=128,
            storage_key=f"tasks/{task_id}/report.md",
            is_deliverable=True,
        )
    ]
    uow = SimpleNamespace(
        tasks=_FakeTaskRepo(task_row),
        events=_FakeEventRepo(rows),
        files=_FakeFileRepo(files),
    )

    service = ReplayService(batch_size=2, max_events=100)
    replay = await service.build_replay(uow, task_id=task_id, user_id=user_id)

    assert [ev.seq for ev in replay.events] == [1, 2, 3, 4]
    assert [f.seq for f in replay.frames] == [2, 3]
    assert replay.frames[0].image_ref == "s3://f2"
    assert replay.frames[1].url == "https://a.test"
    assert len(replay.files) == 1
    assert replay.files[0].path == "report.md"


async def test_replay_denies_non_owner_with_404() -> None:
    """Replay must raise NOT_FOUND_TASK when task does not belong to user."""
    task_row = SimpleNamespace(
        id="tsk_01REPLAY00000000000001",
        user_id="usr_01OWNER000000000000001",
        title="Private",
        mode="fast",
        status="done",
    )
    uow = SimpleNamespace(
        tasks=_FakeTaskRepo(task_row),
        events=_FakeEventRepo([]),
        files=_FakeFileRepo([]),
    )

    with pytest.raises(AppError) as exc_info:
        await ReplayService().build_replay(
            uow,
            task_id="tsk_01REPLAY00000000000001",
            user_id="usr_01ATTACKER000000000002",
        )
    assert exc_info.value.code == ErrorCode.NOT_FOUND_TASK
