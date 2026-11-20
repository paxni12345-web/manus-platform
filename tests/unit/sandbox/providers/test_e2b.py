"""Unit tests for remote E2BProvider lifecycle and HTTP error handling.

Targets: packages/sandbox/providers/e2b.py via httpx.MockTransport.
Invariants: Verifies X-API-Key auth, sandbox lifecycle, exec_raw, and error paths.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from packages.config import Settings
from packages.contracts.sandbox import ExecRequest, SandboxSpec, SandboxStatus
from packages.sandbox.providers.base import SandboxProvider, SandboxProviderError
from packages.sandbox.providers.e2b import E2BProvider

pytestmark = pytest.mark.unit


async def test_e2b_provider_full_lifecycle_via_mock_transport(
    test_settings: Settings,
) -> None:
    """E2BProvider drives create, exec_raw, pause, resume, list, and delete REST."""
    calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("X-API-Key") == "e2b-key-123"
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        calls.append((request.method, request.url.path, body))
        if request.method == "POST" and request.url.path == "/sandboxes":
            return httpx.Response(
                201, json={"sandboxID": "e2b_ext_1", "clientID": "c1.e2b.dev"}
            )
        if request.url.path == "/sandboxes/e2b_ext_1/commands":
            return httpx.Response(
                200, json={"exitCode": 0, "stdout": "ok-e2b", "stderr": ""}
            )
        return httpx.Response(200, json={})

    provider = E2BProvider(
        settings=test_settings,
        api_key="e2b-key-123",
        base_url="https://mock.e2b.local",
        transport=httpx.MockTransport(handler),
    )
    assert isinstance(provider, SandboxProvider)

    info = await provider.create("task_e2b", SandboxSpec(image="e2b-base"))
    sid = str(info.id)
    assert info.provider == "e2b"
    assert info.external_id == "e2b_ext_1"
    assert info.endpoint == "https://8081-c1.e2b.dev"
    assert await provider.get_endpoint(sid) == "https://8081-c1.e2b.dev"
    assert len(await provider.list()) == 1

    res = await provider.exec_raw(sid, ExecRequest(command="echo hi", timeout_s=30))
    assert res.exit_code == 0 and res.stdout == "ok-e2b"

    paused = await provider.stop(sid)
    assert paused.status == SandboxStatus.stopped
    assert await provider.get_endpoint(sid) is None

    resumed = await provider.start(sid)
    assert resumed.status == SandboxStatus.ready
    assert await provider.get_endpoint(sid) == "https://8081-c1.e2b.dev"

    await provider.delete(sid)
    assert await provider.list() == []
    assert [c[:2] for c in calls] == [
        ("POST", "/sandboxes"),
        ("POST", "/sandboxes/e2b_ext_1/commands"),
        ("POST", "/sandboxes/e2b_ext_1/pause"),
        ("POST", "/sandboxes/e2b_ext_1/resume"),
        ("DELETE", "/sandboxes/e2b_ext_1"),
    ]


async def test_e2b_provider_missing_key_and_http_error(
    test_settings: Settings,
) -> None:
    """Missing E2B_API_KEY and HTTP >=400 responses raise SandboxProviderError."""
    no_key = E2BProvider(settings=test_settings, api_key="")
    with pytest.raises(SandboxProviderError, match="E2B_API_KEY is required"):
        await no_key.create("t1", SandboxSpec(image="tpl"))

    def fail_handler(request: httpx.Request) -> httpx.Response:
        _ = request
        return httpx.Response(502, text="bad upstream")

    failing = E2BProvider(
        settings=test_settings,
        api_key="k1",
        transport=httpx.MockTransport(fail_handler),
    )
    with pytest.raises(SandboxProviderError, match=r"502.*bad upstream"):
        await failing.create("t1", SandboxSpec(image="tpl"))
