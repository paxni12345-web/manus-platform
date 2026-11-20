"""Unit tests for ToolServerClient bearer auth, retry rules, errors, and SSE logs.

Targets: packages/sandbox/client.py HTTP/SSE client via httpx.MockTransport.
Invariants: Sends bearer auth, never retries 401 or non-idempotent POST, parses SSE.
"""

from __future__ import annotations

import httpx
import pytest

from packages.contracts.sandbox import ExecRequest
from packages.sandbox.client import ToolServerClient, ToolServerClientError

pytestmark = pytest.mark.unit


async def test_client_sends_bearer_auth_and_fails_fast_on_401() -> None:
    """Bearer header is attached on every request and HTTP 401 never retries."""
    attempts = 0
    seen_headers: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        seen_headers.append(request.headers.get("Authorization", ""))
        return httpx.Response(401, text="Unauthorized")

    client = ToolServerClient(
        "http://sandbox.local",
        auth_token="sbx-secret-tok",
        max_retries=2,
        transport=httpx.MockTransport(handler),
    )
    async with client:
        with pytest.raises(ToolServerClientError) as exc_info:
            await client.health()

    assert exc_info.value.status_code == 401
    assert attempts == 1
    assert seen_headers == ["Bearer sbx-secret-tok"]


async def test_client_retries_502_503_only_when_idempotent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Idempotent GET/DELETE retry on 502/503; POST fails on first attempt."""

    async def no_sleep(_seconds: float) -> None:
        return None

    monkeypatch.setattr("packages.sandbox.client.asyncio.sleep", no_sleep)
    get_calls = 0

    def flaky_get(request: httpx.Request) -> httpx.Response:
        nonlocal get_calls
        _ = request
        get_calls += 1
        if get_calls == 1:
            return httpx.Response(502, text="bad gateway")
        if get_calls == 2:
            return httpx.Response(503, text="restarting")
        return httpx.Response(200, json={"content": "hello", "path": "a.txt"})

    async with ToolServerClient(
        "http://sandbox.local", max_retries=2, transport=httpx.MockTransport(flaky_get)
    ) as client:
        file_res = await client.read_file("a.txt", start_line=1, end_line=10)
    assert file_res == {"content": "hello", "path": "a.txt"}
    assert get_calls == 3

    post_calls = 0

    def post_503(request: httpx.Request) -> httpx.Response:
        nonlocal post_calls
        _ = request
        post_calls += 1
        return httpx.Response(503, text="unavailable")

    async with ToolServerClient(
        "http://sandbox.local", max_retries=2, transport=httpx.MockTransport(post_503)
    ) as client:
        with pytest.raises(ToolServerClientError) as err:
            await client.exec_shell(ExecRequest(command="echo once"))
    assert err.value.status_code == 503
    assert post_calls == 1


async def test_client_transport_error_and_rpc_methods(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Transport errors raise ToolServerClientError; endpoints serialize cleanly."""

    async def no_sleep(_seconds: float) -> None:
        return None

    monkeypatch.setattr("packages.sandbox.client.asyncio.sleep", no_sleep)

    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    async with ToolServerClient(
        "http://sandbox.local",
        max_retries=1,
        transport=httpx.MockTransport(timeout_handler),
    ) as err_client:
        with pytest.raises(ToolServerClientError, match="transport error"):
            await err_client.health()

    seen: list[tuple[str, str]] = []

    def rpc_handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path))
        if request.url.path == "/shell/exec":
            return httpx.Response(200, json={"exit_code": 0, "stdout": "done"})
        if request.url.path == "/files":
            return httpx.Response(200, json={"written": True})
        if request.url.path == "/ports":
            return httpx.Response(200, json={"ports": [{"port": 8000}]})
        return httpx.Response(200, json={"ok": True})

    async with ToolServerClient(
        "http://sandbox.local", transport=httpx.MockTransport(rpc_handler)
    ) as client:
        ex = await client.exec_shell(ExecRequest(command="pwd"))
        wr = await client.write_file("hello.txt", "world")
        ports = await client.list_ports()
        await client.kill_session("sess_1")

    assert ex.stdout == "done"
    assert wr == {"written": True}
    assert ports == [{"port": 8000}]
    assert ("DELETE", "/shell/sess_1") in seen


async def test_client_streams_sse_shell_output() -> None:
    """stream_shell_output parses JSON SSE frames from GET /shell/{id}/output."""
    sse_body = (
        b'event: chunk\ndata: {"seq": 1, "text": "line1\\n"}\n\n'
        b'data: {"seq": 2, "text": "done", "eof": true}\n\n'
    )

    def sse_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["cursor"] == "5"
        return httpx.Response(
            200,
            headers={"Content-Type": "text/event-stream"},
            content=sse_body,
        )

    async with ToolServerClient(
        "http://sandbox.local", transport=httpx.MockTransport(sse_handler)
    ) as client:
        frames = [f async for f in client.stream_shell_output("s1", cursor=5)]

    assert frames == [
        {"seq": 1, "text": "line1\n"},
        {"seq": 2, "text": "done", "eof": True},
    ]
