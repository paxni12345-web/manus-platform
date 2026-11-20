"""Unit tests for streaming-safe FastAPI/ASGI ObservabilityMiddleware."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

import packages.observability.fastapi_middleware as mw_mod
from packages.observability.context import (
    clear_context,
    get_request_id,
    get_trace_id,
)
from packages.observability.fastapi_middleware import (
    ObservabilityMiddleware,
    install_observability_middleware,
)
from packages.observability.tracing import (
    clear_finished_spans,
    get_finished_spans,
)


def _make_app() -> FastAPI:
    app = FastAPI()
    install_observability_middleware(app)

    @app.get("/healthz")
    async def healthz() -> dict[str, bool]:
        return {"ok": True}

    @app.get("/items")
    async def items(request: Request) -> dict[str, Any]:
        del request
        return {"request_id": get_request_id(), "trace_id": get_trace_id()}

    @app.get("/stream")
    async def stream() -> StreamingResponse:
        async def _gen() -> AsyncIterator[bytes]:
            yield b"event: tick\ndata: 1\n\n"
            yield b"event: tick\ndata: 2\n\n"

        return StreamingResponse(_gen(), media_type="text/event-stream")

    @app.get("/boom")
    async def boom() -> dict[str, bool]:
        raise RuntimeError("unhandled failure")

    return app


@pytest.mark.asyncio
async def test_request_id_traceparent_and_context_reset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_context()
    clear_finished_spans()
    logs: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.setattr(mw_mod._LOG, "info", lambda msg, **kw: logs.append((msg, kw)))

    app = _make_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r1 = await client.get("/items")
        assert r1.status_code == 200
        req_id = r1.headers["X-Request-ID"]
        trace_id = r1.headers["X-Trace-ID"]
        assert r1.json() == {"request_id": req_id, "trace_id": trace_id}
        assert get_request_id() is None
        assert get_trace_id() is None

        incoming_tid = "a" * 32
        r2 = await client.get(
            "/items",
            headers={
                "X-Request-ID": "req-custom-7",
                "traceparent": f"00-{incoming_tid}-{'b' * 16}-01",
            },
        )
        assert r2.headers["X-Request-ID"] == "req-custom-7"
        assert r2.headers["X-Trace-ID"] == incoming_tid

        r_health = await client.get("/healthz")
        assert r_health.status_code == 200

    assert len(logs) == 2
    assert all(msg == "http.request" for msg, _ in logs)
    assert all(kw["path"] == "/items" for _, kw in logs)


@pytest.mark.asyncio
async def test_streaming_sse_and_error_cleanup() -> None:
    clear_context()
    clear_finished_spans()
    app = _make_app()

    chunks: list[bytes] = []
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        async with client.stream("GET", "/stream") as resp:
            assert resp.status_code == 200
            assert "X-Request-ID" in resp.headers
            assert "X-Trace-ID" in resp.headers
            async for chunk in resp.aiter_bytes():
                chunks.append(chunk)

    assert b"".join(chunks) == (b"event: tick\ndata: 1\n\nevent: tick\ndata: 2\n\n")

    err_client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, raise_app_exceptions=True),
        base_url="http://test",
    )
    async with err_client:
        with pytest.raises(RuntimeError, match="unhandled failure"):
            await err_client.get("/boom")

    assert get_request_id() is None
    assert get_trace_id() is None
    spans = get_finished_spans()
    boom_span = next(s for s in spans if s.attributes.get("http.path") == "/boom")
    assert boom_span.status == "error"
    assert boom_span.error_type == "RuntimeError"
    assert boom_span.attributes["http.status_code"] == 500


@pytest.mark.asyncio
async def test_non_http_scope_passes_through_untouched() -> None:
    called: list[str] = []

    async def inner(scope: Any, receive: Any, send: Any) -> None:
        del receive, send
        called.append(str(scope["type"]))

    mw = ObservabilityMiddleware(inner)

    async def _recv() -> dict[str, Any]:
        return {}

    async def _send(_msg: Any) -> None:
        return None

    await mw({"type": "websocket", "path": "/ws"}, _recv, _send)
    assert called == ["websocket"]
