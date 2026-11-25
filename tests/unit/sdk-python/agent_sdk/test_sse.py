"""Unit tests for SSEParser and reconnecting stream_sse_sync / async."""

from __future__ import annotations

import httpx
from agent_sdk.sse import SSEParser, stream_sse_async, stream_sse_sync


def test_sse_parser_deduplicates_ids_and_parses_json() -> None:
    parser = SSEParser()
    for line in [
        ": keepalive",
        "id: ev-1",
        "event: step.started",
        'data: {"step": 1}',
        "",
    ]:
        ev = parser.feed_line(line)
    assert ev is not None
    assert ev.id == "ev-1"
    assert ev.event == "step.started"
    assert ev.data == {"step": 1}

    # Duplicate event ID should be ignored
    for line in ["id: ev-1", "event: step.started", 'data: {"step": 1}', ""]:
        dup = parser.feed_line(line)
    assert dup is None


def test_stream_sse_sync_reconnects_with_last_event_id_without_dropping() -> None:
    seen_last_ids: list[str | None] = []
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        seen_last_ids.append(request.headers.get("Last-Event-ID"))
        if call_count == 1:
            raise httpx.ReadTimeout("mid-stream drop", request=request)
        if call_count == 2:
            # Simulates partial stream before another drop after ev-1
            return httpx.Response(
                200,
                text='id: 1\nevent: token\ndata: {"t": "a"}\n\n',
            )
        return httpx.Response(
            200,
            text='id: 2\nevent: task.completed\ndata: {"ok": true}\n\n',
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        events = list(
            stream_sse_sync(
                http,
                "https://api.test/v1/tasks/t1/events",
                last_event_id="0",
                max_reconnects=3,
                reconnect_delay=0.0,
                sleep_fn=lambda _: None,
            )
        )
    assert [e.id for e in events] == ["1"]
    assert seen_last_ids == ["0", "0"]


async def test_stream_sse_async_reconnects_on_transport_error() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ConnectError("drop", request=request)
        return httpx.Response(
            200,
            text='id: 1\nevent: task.completed\ndata: {"done": true}\n\n',
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        events = [
            ev
            async for ev in stream_sse_async(
                http,
                "https://api.test/v1/tasks/t1/events",
                max_reconnects=2,
                reconnect_delay=0.0,
            )
        ]
    assert len(events) == 1
    assert events[0].event == "task.completed"
    assert calls == 2
