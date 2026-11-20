"""Server-Sent Events streaming endpoint for real-time task execution logs.

Streams DB backfill and Redis Pub/Sub live updates with ``Last-Event-ID``
resume, 15-second keepalive comments, and automatic close on terminal events.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import StreamingResponse

from apps.api.deps import (
    AuthenticatedUser,
    get_current_user,
    get_redis,
    get_uow,
)
from apps.api.services.event_stream import AsyncPubSubSource, EventStreamService
from packages.contracts.errors import AppError, ErrorCode
from packages.db.unit_of_work import UnitOfWork

router = APIRouter(prefix="/v1/tasks", tags=["events"])

DEFAULT_SSE_KEEPALIVE_SECONDS = 15.0
SSE_RESPONSE_HEADERS: dict[str, str] = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


class _NoopPubSubHandle:
    """Idle Pub/Sub stub when no live Redis listener is available."""

    async def subscribe(self, *channels: str) -> None:
        _ = channels

    async def unsubscribe(self, *channels: str) -> None:
        _ = channels

    async def listen(self) -> AsyncIterator[Mapping[str, Any]]:
        empty: tuple[Mapping[str, Any], ...] = ()
        for item in empty:
            yield item

    async def aclose(self) -> None:
        return None


class _NoopPubSubSource:
    """Fallback ``AsyncPubSubSource`` returning an empty Pub/Sub handle."""

    def pubsub(self, **kwargs: Any) -> _NoopPubSubHandle:
        _ = kwargs
        return _NoopPubSubHandle()


class _ShortLivedEventReader:
    """Event reader opening short-lived UoW sessions per DB backfill query."""

    def __init__(self, session_factory: Any) -> None:
        self._session_factory = session_factory

    async def list_since(
        self,
        task_id: str,
        since_seq: int = 0,
        limit: int = 200,
    ) -> Sequence[Any]:
        async with UnitOfWork(
            session_factory=self._session_factory,
            autocommit=False,
        ) as uow:
            return await uow.events.list_since(
                task_id,
                since_seq=since_seq,
                limit=limit,
            )


def parse_last_event_id(
    header_value: str | None,
    query_value: int | None,
) -> int:
    """Parse ``Last-Event-ID`` header or query fallback into non-negative int."""
    if header_value is not None:
        cleaned = header_value.strip()
        if not cleaned:
            return 0
        try:
            parsed = int(cleaned)
        except ValueError as exc:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Last-Event-ID header must be a non-negative integer.",
            ) from exc
        if parsed < 0:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Last-Event-ID header must be >= 0.",
            )
        return parsed
    if query_value is not None:
        return query_value
    return 0


def _resolve_event_reader(request: Request, uow: Any) -> Any:
    """Use short-lived sessions in production, or test UoW events when mocked."""
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is not None and get_uow not in request.app.dependency_overrides:
        return _ShortLivedEventReader(session_factory)
    return uow.events


@router.get("/{task_id}/events")
async def stream_task_events(
    task_id: str,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    redis: Annotated[Any, Depends(get_redis)],
    last_event_id_header: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
    last_event_id: Annotated[int | None, Query(ge=0)] = None,
) -> StreamingResponse:
    """Stream SSE events for an owned task starting after ``Last-Event-ID``."""
    task = await uow.tasks.get_for_user(task_id, user.id)
    if task is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found.")

    since_seq = parse_last_event_id(last_event_id_header, last_event_id)
    reader = _resolve_event_reader(request, uow)
    pubsub_source: AsyncPubSubSource = (
        cast(AsyncPubSubSource, redis)
        if redis is not None and hasattr(redis, "pubsub")
        else _NoopPubSubSource()
    )
    service = EventStreamService(reader, pubsub_source)
    keepalive_s = float(
        getattr(
            request.app.state,
            "sse_keepalive_seconds",
            DEFAULT_SSE_KEEPALIVE_SECONDS,
        )
    )

    return StreamingResponse(
        service.stream_sse(
            str(task.id),
            last_event_id=since_seq,
            keepalive_seconds=keepalive_s,
            stop_on_terminal=True,
        ),
        media_type="text/event-stream",
        headers=dict(SSE_RESPONSE_HEADERS),
    )


__all__ = [
    "DEFAULT_SSE_KEEPALIVE_SECONDS",
    "SSE_RESPONSE_HEADERS",
    "parse_last_event_id",
    "router",
]
