"""Replay timeline assembly service combining events, files, and frames.

Loads task events in strictly ascending ``seq`` order, attaches task files,
and extracts an indexed list of browser frame snapshots for replay scrubbing.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from pydantic import BaseModel, Field

from apps.api.routers.share import file_to_ref, task_to_summary
from apps.api.services.event_stream import row_to_event
from packages.contracts.api import ReplayResponse
from packages.contracts.common import UtcDateTime
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.events.union import AnyEvent
from packages.observability import traced

DEFAULT_REPLAY_BATCH_SIZE = 500
DEFAULT_MAX_REPLAY_EVENTS = 5000


class BrowserFrameIndexEntry(BaseModel):
    """Indexed browser screenshot frame extracted from task replay events."""

    seq: int = Field(..., ge=1)
    event_id: str
    ts: UtcDateTime
    image_ref: str
    url: str = ""
    title: str = ""


class TaskReplayResponse(ReplayResponse):
    """Replay response extending ``ReplayResponse`` with indexed browser frames."""

    frames: list[BrowserFrameIndexEntry] = Field(default_factory=list)


def extract_browser_frames(events: Sequence[AnyEvent]) -> list[BrowserFrameIndexEntry]:
    """Extract ordered browser frame entries from validated replay events."""
    frames: list[BrowserFrameIndexEntry] = []
    for event in events:
        if event.type != EventType.browser_frame:
            continue
        payload = event.payload
        image_ref = str(getattr(payload, "image_ref", ""))
        url = str(getattr(payload, "url", ""))
        title = str(getattr(payload, "title", ""))
        frames.append(
            BrowserFrameIndexEntry(
                seq=int(event.seq),
                event_id=str(event.id),
                ts=event.ts,
                image_ref=image_ref,
                url=url,
                title=title,
            )
        )
    return frames


def sort_and_dedupe_events(events: Sequence[AnyEvent]) -> list[AnyEvent]:
    """Order events strictly by ascending ``seq`` while deduplicating ``seq``."""
    by_seq: dict[int, AnyEvent] = {}
    for ev in events:
        seq = int(ev.seq)
        if seq not in by_seq:
            by_seq[seq] = ev
    return [by_seq[seq] for seq in sorted(by_seq)]


class ReplayService:
    """Build deterministic owner-scoped replay timelines from DB repositories."""

    def __init__(
        self,
        *,
        batch_size: int = DEFAULT_REPLAY_BATCH_SIZE,
        max_events: int = DEFAULT_MAX_REPLAY_EVENTS,
    ) -> None:
        self._batch_size = max(1, batch_size)
        self._max_events = max(self._batch_size, max_events)

    async def _load_events_ordered(
        self,
        uow: Any,
        *,
        task_id: str,
        since_seq: int = 0,
    ) -> list[AnyEvent]:
        """Paginate task events from ``since_seq`` and sort strictly by ``seq``."""
        collected: list[AnyEvent] = []
        cursor_seq = max(0, since_seq)
        while len(collected) < self._max_events:
            remaining = self._max_events - len(collected)
            limit = min(self._batch_size, remaining)
            rows = await uow.events.list_since(
                task_id, since_seq=cursor_seq, limit=limit
            )
            if not rows:
                break
            batch = [row_to_event(row) for row in rows]
            collected.extend(batch)
            highest = max(int(ev.seq) for ev in batch)
            if highest <= cursor_seq or len(rows) < limit:
                break
            cursor_seq = highest
        return sort_and_dedupe_events(collected)

    @traced("replay.build_replay")
    async def build_replay(
        self,
        uow: Any,
        *,
        task_id: str,
        user_id: str,
        since_seq: int = 0,
    ) -> TaskReplayResponse:
        """Assemble replay timeline (events, files, frames index) for task owner."""
        task = await uow.tasks.get_for_user(task_id, user_id)
        if task is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found.")

        events = await self._load_events_ordered(
            uow,
            task_id=str(task.id),
            since_seq=since_seq,
        )
        raw_files = (
            await uow.files.list_by_task(str(task.id), latest_only=True)
            if hasattr(uow, "files")
            else []
        )
        files = [file_to_ref(row) for row in raw_files]
        frames = extract_browser_frames(events)
        return TaskReplayResponse(
            task=task_to_summary(task),
            events=events,
            files=files,
            frames=frames,
        )


__all__ = [
    "BrowserFrameIndexEntry",
    "DEFAULT_MAX_REPLAY_EVENTS",
    "DEFAULT_REPLAY_BATCH_SIZE",
    "ReplayService",
    "TaskReplayResponse",
    "extract_browser_frames",
    "sort_and_dedupe_events",
]
