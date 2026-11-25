"""Unit tests for GVisorDockerProvider and container config builder."""

from __future__ import annotations

from typing import Literal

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
from packages.sandbox.providers.gvisor_docker import (
    GVISOR_RUNTIME_NAME,
    GVisorDockerProvider,
    build_gvisor_container_config,
)


def _spec(*, mode: Literal["restricted_public", "none"] = "none") -> SandboxSpec:
    return SandboxSpec(
        image="manus/sandbox:latest",
        limits=ResourceLimits(
            cpu_cores=1.0, memory_mb=1024, disk_mb=2048, pids_limit=64
        ),
        network=NetworkPolicy(mode=mode),
        env={"APP_ENV": "sandbox"},
    )


def test_build_gvisor_container_config_sets_runsc_and_hardening() -> None:
    cfg = build_gvisor_container_config("task-gv", _spec(mode="none"))
    assert cfg["runtime"] == GVISOR_RUNTIME_NAME
    assert cfg["read_only"] is True
    assert cfg["cap_drop"] == ["ALL"]
    assert "no-new-privileges:true" in cfg["security_opt"]
    assert cfg["pids_limit"] == 64
    assert cfg["mem_limit"] == "1024m"
    assert cfg["nano_cpus"] == 1_000_000_000
    assert cfg["network_disabled"] is True
    assert cfg["env"]["MPLBACKEND"] == "Agg"
    assert cfg["labels"]["manus.runtime"] == "runsc"


async def test_gvisor_docker_provider_lifecycle_offline() -> None:
    provider = GVisorDockerProvider(
        settings=Settings.model_construct(
            sandbox=SandboxSettings(),
            db=DatabaseSettings.model_construct(),
            redis=RedisSettings.model_construct(),
        )
    )
    info = await provider.create("task-gv", _spec(mode="restricted_public"))
    assert info.provider == "gvisor_docker"
    assert info.status == SandboxStatus.ready
    assert info.external_id.startswith("runsc-")

    res = await provider.exec_raw(info.id, ExecRequest(command="id"))
    assert res.exit_code == 0

    stopped = await provider.stop(info.id)
    assert stopped.status == SandboxStatus.stopped
    assert stopped.endpoint is None

    with pytest.raises(SandboxProviderError):
        await provider.exec_raw(info.id, ExecRequest(command="id"))

    started = await provider.start(info.id)
    assert started.status == SandboxStatus.ready
    assert await provider.get_endpoint(info.id) == started.endpoint
    assert len(await provider.list()) == 1

    await provider.delete(info.id)
    assert await provider.list() == []
    with pytest.raises(SandboxProviderError):
        await provider.delete(info.id)
