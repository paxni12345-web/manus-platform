"""Server-Sent Events (SSE) parser and reconnecting streamer."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Any

import httpx

from agent_sdk.models import TaskEvent

TERMINAL_EVENTS: frozenset[str] = frozenset(
    {"task.completed", "task.failed", "task.cancelled", "done"}
)


class SSEParser:
    """Incremental line-based SSE parser with event-ID deduplication."""

    def __init__(self) -> None:
        self._event_type: str = "message"
        self._event_id: str | None = None
        self._data_lines: list[str] = []
        self._seen_ids: set[str] = set()
        self.last_event_id: str | None = None

    def feed_line(self, line: str) -> TaskEvent | None:
        """Consume one line and emit a ``TaskEvent`` on blank line."""
        clean = line.rstrip("\r")
        if clean == "":
            return self._flush()
        if clean.startswith(":"):
            return None

        field, _, value = clean.partition(":")
        if value.startswith(" "):
            value = value[1:]

        if field == "event":
            self._event_type = value or "message"
        elif field == "id":
            self._event_id = value
        elif field == "data":
            self._data_lines.append(value)
        return None

    def _flush(self) -> TaskEvent | None:
        if not self._data_lines and self._event_id is None:
            self._event_type = "message"
            return None

        raw_data = "\n".join(self._data_lines)
        event_type = self._event_type
        event_id = self._event_id

        self._event_type = "message"
        self._event_id = None
        self._data_lines = []

        if event_id is not None:
            self.last_event_id = event_id
            if event_id in self._seen_ids:
                return None
            self._seen_ids.add(event_id)

        parsed: dict[str, Any]
        if raw_data:
            try:
                loaded = json.loads(raw_data)
                parsed = loaded if isinstance(loaded, dict) else {"value": loaded}
            except json.JSONDecodeError:
                parsed = {"text": raw_data}
        else:
            parsed = {}

        return TaskEvent(id=event_id, event=event_type, data=parsed, raw=raw_data)


def stream_sse_sync(
    client: httpx.Client,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    last_event_id: str | None = None,
    max_reconnects: int = 5,
    reconnect_delay: float = 0.5,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Iterator[TaskEvent]:
    """Stream SSE events synchronously, reconnecting with ``Last-Event-ID`` on drops."""
    parser = SSEParser()
    if last_event_id is not None:
        parser.last_event_id = last_event_id

    attempts = 0
    while True:
        req_headers = dict(headers or {})
        req_headers.setdefault("Accept", "text/event-stream")
        if parser.last_event_id is not None:
            req_headers["Last-Event-ID"] = parser.last_event_id

        try:
            with client.stream("GET", url, headers=req_headers) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    ev = parser.feed_line(line)
                    if ev is not None:
                        yield ev
                        if ev.event in TERMINAL_EVENTS:
                            return
                flushed = parser.feed_line("")
                if flushed is not None:
                    yield flushed
            return
        except (httpx.TransportError, httpx.TimeoutException):
            attempts += 1
            if attempts > max_reconnects:
                raise
            sleep_fn(reconnect_delay * attempts)


async def stream_sse_async(
    client: httpx.AsyncClient,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    last_event_id: str | None = None,
    max_reconnects: int = 5,
    reconnect_delay: float = 0.5,
) -> AsyncIterator[TaskEvent]:
    """Stream SSE events asynchronously, reconnecting with ``Last-Event-ID``."""
    parser = SSEParser()
    if last_event_id is not None:
        parser.last_event_id = last_event_id

    attempts = 0
    while True:
        req_headers = dict(headers or {})
        req_headers.setdefault("Accept", "text/event-stream")
        if parser.last_event_id is not None:
            req_headers["Last-Event-ID"] = parser.last_event_id

        try:
            async with client.stream("GET", url, headers=req_headers) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    ev = parser.feed_line(line)
                    if ev is not None:
                        yield ev
                        if ev.event in TERMINAL_EVENTS:
                            return
                flushed = parser.feed_line("")
                if flushed is not None:
                    yield flushed
            return
        except (httpx.TransportError, httpx.TimeoutException):
            attempts += 1
            if attempts > max_reconnects:
                raise
            await asyncio.sleep(reconnect_delay * attempts)
