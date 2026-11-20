"""SSE wire frame encoder and 15-second keepalive heartbeat stream wrapper.

Callers: apps.api.services.event_stream, apps.api.routers.tasks (SSE endpoint).
Constraints: Canonical `id: <seq>\\nevent: <type>\\ndata: <json>\\n\\n` framing.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator, Mapping
from typing import Any

from packages.contracts.events.base import BaseEvent, format_sse_frame

DEFAULT_KEEPALIVE_SECONDS = 15.0
DEFAULT_RETRY_MS = 3_000
HEARTBEAT_FRAME = ": heartbeat\n\n"


def encode_sse_event(event: BaseEvent) -> str:
    """Serialize a typed BaseEvent into a canonical SSE wire frame."""
    return format_sse_frame(event)


def encode_sse_frame(
    *,
    data: str | Mapping[str, Any],
    event: str | None = None,
    event_id: str | int | None = None,
    retry_ms: int | None = None,
) -> str:
    """Encode arbitrary SSE event fields using RFC 8895 wire framing."""
    lines: list[str] = []
    if retry_ms is not None:
        if retry_ms < 0:
            raise ValueError("retry_ms must be non-negative")
        lines.append(f"retry: {retry_ms}")
    if event_id is not None:
        lines.append(f"id: {event_id}")
    if event is not None:
        lines.append(f"event: {event}")

    payload = data if isinstance(data, str) else json.dumps(data, separators=(",", ":"))
    data_lines = payload.splitlines() or [""]
    lines.extend(f"data: {line}" for line in data_lines)
    return "\n".join(lines) + "\n\n"


def encode_retry_directive(retry_ms: int = DEFAULT_RETRY_MS) -> str:
    """Encode an SSE client reconnection delay directive."""
    if retry_ms < 0:
        raise ValueError("retry_ms must be non-negative")
    return f"retry: {retry_ms}\n\n"


def encode_heartbeat(comment: str = "heartbeat") -> str:
    """Encode an SSE comment frame used as a keepalive ping."""
    cleaned = comment.replace("\r", " ").replace("\n", " ").strip() or "heartbeat"
    return f": {cleaned}\n\n"


async def _next_item(events: AsyncIterator[BaseEvent | str]) -> BaseEvent | str:
    return await events.__anext__()


async def with_keepalive(
    events: AsyncIterator[BaseEvent | str],
    *,
    keepalive_seconds: float = DEFAULT_KEEPALIVE_SECONDS,
    retry_ms: int | None = DEFAULT_RETRY_MS,
    emit_initial_retry: bool = False,
) -> AsyncIterator[str]:
    """Yield formatted SSE frames while injecting periodic keepalive pings."""
    if keepalive_seconds <= 0:
        raise ValueError("keepalive_seconds must be positive")

    if emit_initial_retry and retry_ms is not None:
        yield encode_retry_directive(retry_ms)

    pending: asyncio.Task[BaseEvent | str] | None = asyncio.create_task(
        _next_item(events)
    )
    try:
        while pending is not None:
            done, _ = await asyncio.wait({pending}, timeout=keepalive_seconds)
            if not done:
                yield HEARTBEAT_FRAME
                continue
            try:
                item = pending.result()
            except StopAsyncIteration:
                pending = None
                break
            pending = asyncio.create_task(_next_item(events))
            yield item if isinstance(item, str) else encode_sse_event(item)
    finally:
        if pending is not None and not pending.done():
            pending.cancel()
            with contextlib.suppress(asyncio.CancelledError, StopAsyncIteration):
                await pending
        aclose = getattr(events, "aclose", None)
        if callable(aclose):
            with contextlib.suppress(Exception):
                await aclose()


__all__ = [
    "DEFAULT_KEEPALIVE_SECONDS",
    "DEFAULT_RETRY_MS",
    "HEARTBEAT_FRAME",
    "encode_heartbeat",
    "encode_retry_directive",
    "encode_sse_event",
    "encode_sse_frame",
    "with_keepalive",
]
