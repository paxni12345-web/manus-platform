"""Unit tests for FirecrackerProvider and HttpFirecrackerAgentClient."""

from __future__ import annotations

import json

import httpx
import pytest

from packages.config.settings import (
    DatabaseSettings,
    RedisSettings,
    SandboxSettings,
    Settings,
)
from packages.contracts.sandbox import (
    ExecRequest,
    NetworkPolicy,
    ResourceLimits,
    SandboxSpec,
    SandboxStatus,
)
from packages.sandbox.providers.base import SandboxProviderError
from packages.sandbox.providers.firecracker import (
    FirecrackerProvider,
    HttpFirecrackerAgentClient,
)


def _spec() -> SandboxSpec:
    return SandboxSpec(
        image="manus/sandbox:latest",
        limits=ResourceLimits(cpu_cores=2.0, memory_mb=2048, disk_mb=4096),
        network=NetworkPolicy(mode="restricted_public", allow_domains=["example.com"]),
        env={"ENV": "test"},
    )


def _settings() -> Settings:
    return Settings.model_construct(
        sandbox=SandboxSettings(),
        db=DatabaseSettings.model_construct(),
        redis=RedisSettings.model_construct(),
    )


async def test_firecracker_provider_lifecycle_in_memory() -> None:
    provider = FirecrackerProvider(settings=_settings())
    info = await provider.create("task-fc", _spec())
    assert info.provider == "firecracker"
    assert info.status == SandboxStatus.ready
    assert info.endpoint is not None

    res = await provider.exec_raw(info.id, ExecRequest(command="uname -a"))
    assert res.exit_code == 0

    stopped = await provider.stop(info.id)
    assert stopped.status == SandboxStatus.stopped
    assert stopped.endpoint is None

    with pytest.raises(SandboxProviderError):
        await provider.exec_raw(info.id, ExecRequest(command="ls"))

    resumed = await provider.start(info.id)
    assert resumed.status == SandboxStatus.ready
    assert await provider.get_endpoint(info.id) == resumed.endpoint
    assert len(await provider.list()) == 1

    await provider.delete(info.id)
    assert await provider.list() == []
    with pytest.raises(SandboxProviderError):
        await provider.delete(info.id)


async def test_http_firecracker_agent_client_mock_transport() -> None:
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        if request.url.path.endswith("/exec"):
            return httpx.Response(
                200,
                json={"exit_code": 0, "stdout": "ok\n", "stderr": "", "duration_ms": 2},
            )
        if request.url.path == "/vms/bad":
            return httpx.Response(500, json={"error": "boom"})
        body = json.loads(request.content or b"{}")
        return httpx.Response(
            200, json={"vm_id": "fc-1", "endpoint": "http://fc-1.local:8081", **body}
        )

    client = HttpFirecrackerAgentClient(transport=httpx.MockTransport(handler))
    provider = FirecrackerProvider(
        settings=_settings(),
        agent_client=client,
    )

    info = await provider.create("task-http", _spec())
    assert info.endpoint == "http://fc-1.local:8081"
    exec_res = await provider.exec_raw(info.id, ExecRequest(command="echo ok"))
    assert exec_res.stdout == "ok\n"
    await provider.stop(info.id)
    await provider.start(info.id)
    await provider.delete(info.id)

    assert len(calls) == 5
    with pytest.raises(SandboxProviderError):
        await client.create_vm("bad", {})


def test_firecracker_registry_and_production_guard() -> None:
    from packages.sandbox.providers import create_provider

    prov = create_provider("firecracker", settings=_settings())
    assert isinstance(prov, FirecrackerProvider)
    prod_cfg = _settings().model_copy(update={"app_env": "production"})
    with pytest.raises(SandboxProviderError, match="production"):
        FirecrackerProvider(settings=prod_cfg)
