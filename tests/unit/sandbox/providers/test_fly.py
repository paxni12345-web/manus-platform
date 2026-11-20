"""Unit tests for remote FlyProvider lifecycle and HTTP error handling.

Targets: packages/sandbox/providers/fly.py via httpx.MockTransport.
Invariants: Verifies Bearer auth, machine lifecycle, endpoint derivation, and errors.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from packages.config import Settings
from packages.contracts.sandbox import (
    ExecRequest,
    ResourceLimits,
    SandboxSpec,
    SandboxStatus,
)
from packages.sandbox.providers.base import SandboxProvider, SandboxProviderError
from packages.sandbox.providers.fly import FlyProvider

pytestmark = pytest.mark.unit


async def test_fly_provider_full_lifecycle_via_mock_transport(
    test_settings: Settings,
) -> None:
    """FlyProvider drives machine create, exec_raw, stop, start, list, and delete."""
    calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("Authorization") == "Bearer fly-tok-1"
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        calls.append((request.method, request.url.path, body))
        if (
            request.method == "POST"
            and request.url.path == "/v1/apps/manus-sbx/machines"
        ):
            return httpx.Response(201, json={"id": "mach_99", "private_ip": "fdaa::1"})
        if request.url.path == "/v1/apps/manus-sbx/machines/mach_99/exec":
            return httpx.Response(
                200, json={"exit_code": 0, "stdout": "ok-fly", "stderr": ""}
            )
        return httpx.Response(200, json={})

    provider = FlyProvider(
        settings=test_settings,
        api_token="fly-tok-1",
        app_name="manus-sbx",
        base_url="https://mock.fly.local",
        transport=httpx.MockTransport(handler),
    )
    assert isinstance(provider, SandboxProvider)

    spec = SandboxSpec(
        image="registry.fly.io/manus:v1",
        limits=ResourceLimits(cpu_cores=1.5, memory_mb=128),
    )
    info = await provider.create("task_fly", spec)
    sid = str(info.id)
    assert info.provider == "fly"
    assert info.external_id == "mach_99"
    assert info.endpoint == "http://[fdaa::1]:8081"
    assert await provider.get_endpoint(sid) == "http://[fdaa::1]:8081"
    assert len(await provider.list()) == 1

    create_body = calls[0][2]
    assert create_body is not None
    assert create_body["config"]["guest"] == {
        "cpu_kind": "shared",
        "cpus": 2,
        "memory_mb": 256,
    }

    res = await provider.exec_raw(sid, ExecRequest(command="uname -a"))
    assert res.exit_code == 0 and res.stdout == "ok-fly"

    stopped = await provider.stop(sid)
    assert stopped.status == SandboxStatus.stopped
    assert await provider.get_endpoint(sid) is None

    started = await provider.start(sid)
    assert started.status == SandboxStatus.ready
    assert await provider.get_endpoint(sid) == "http://[fdaa::1]:8081"

    await provider.delete(sid)
    assert await provider.list() == []
    assert [c[:2] for c in calls] == [
        ("POST", "/v1/apps/manus-sbx/machines"),
        ("POST", "/v1/apps/manus-sbx/machines/mach_99/exec"),
        ("POST", "/v1/apps/manus-sbx/machines/mach_99/stop"),
        ("POST", "/v1/apps/manus-sbx/machines/mach_99/start"),
        ("DELETE", "/v1/apps/manus-sbx/machines/mach_99"),
    ]


async def test_fly_provider_fallback_endpoint_missing_creds_and_http_error(
    test_settings: Settings,
) -> None:
    """Missing creds fail fast; omitted IP falls back to app URL; HTTP 500 raises."""
    no_creds = FlyProvider(settings=test_settings, api_token="", app_name="")
    with pytest.raises(SandboxProviderError, match="FLY_API_TOKEN and FLY_APP_NAME"):
        await no_creds.create("t1", SandboxSpec(image="img"))

    def no_ip_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/exec"):
            return httpx.Response(500, text="machine crashed")
        return httpx.Response(201, json={"id": "mach_2"})

    provider = FlyProvider(
        settings=test_settings,
        api_token="tok",
        app_name="my-app",
        transport=httpx.MockTransport(no_ip_handler),
    )
    info = await provider.create("t2", SandboxSpec(image="img"))
    assert info.endpoint == "https://my-app.fly.dev"
    with pytest.raises(SandboxProviderError, match=r"500.*machine crashed"):
        await provider.exec_raw(str(info.id), ExecRequest(command="id"))
