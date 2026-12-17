"""Unit tests for hardened DockerProvider and build_docker_run_kwargs (ADR-005).

Targets: packages/sandbox/providers/docker.py with mocked Docker SDK containers.
Invariants: Non-root 10001:10001, cap_drop ALL, seccomp, read_only, tmpfs, and limits.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from packages.config import Settings
from packages.contracts.sandbox import (
    ExecRequest,
    NetworkPolicy,
    ResourceLimits,
    SandboxSpec,
    SandboxStatus,
)
from packages.sandbox.providers.base import SandboxProviderError
from packages.sandbox.providers.docker import DockerProvider, build_docker_run_kwargs
from packages.sandbox.tokens import derive_sandbox_auth_secret

pytestmark = [pytest.mark.unit, pytest.mark.security]


class FakeContainer:
    """In-memory stand-in for docker.models.containers.Container."""

    def __init__(self, cid: str, kwargs: dict[str, Any]) -> None:
        self.id = cid
        self.kwargs = kwargs
        self.labels: dict[str, str] = dict(kwargs.get("labels", {}))
        self.status = "running"
        self.attrs: dict[str, Any] = {
            "NetworkSettings": {"Ports": {"8081/tcp": [{"HostPort": "49152"}]}}
        }
        self.actions: list[str] = []
        self.removed_flags: dict[str, Any] = {}

    def reload(self) -> None:
        self.actions.append("reload")

    def stop(self, timeout: int = 5) -> None:
        self.actions.append(f"stop:{timeout}")
        self.status = "exited"

    def start(self) -> None:
        self.actions.append("start")
        self.status = "running"

    def remove(self, *, force: bool = False, v: bool = False) -> None:
        self.actions.append("remove")
        self.removed_flags = {"force": force, "v": v}

    def exec_run(
        self,
        cmd: list[str],
        *,
        workdir: str | None = None,
        environment: dict[str, str] | None = None,
        demux: bool = False,
    ) -> SimpleNamespace:
        self.actions.append(f"exec:{cmd[-1]}@{workdir}:demux={demux}")
        _ = environment
        return SimpleNamespace(exit_code=0, output=(b"ok-out\n", b"ok-err\n"))


class FakeDockerClient:
    """Minimal Docker SDK stub capturing containers.run/get/list calls."""

    def __init__(self) -> None:
        self.by_id: dict[str, FakeContainer] = {}
        self.last_run_kwargs: dict[str, Any] | None = None
        self.containers = self

    def run(self, **kwargs: Any) -> FakeContainer:
        self.last_run_kwargs = kwargs
        c = FakeContainer("ctr_abc123", kwargs)
        self.by_id[c.id] = c
        return c

    def get(self, container_id: str) -> FakeContainer:
        if container_id not in self.by_id:
            raise KeyError(container_id)
        return self.by_id[container_id]

    def list(
        self, *, all: bool = False, filters: dict[str, Any] | None = None
    ) -> list[FakeContainer]:  # noqa: A002
        _ = (all, filters)
        return list(self.by_id.values())


def test_build_docker_run_kwargs_enforces_adr005_isolation(tmp_path: Path) -> None:
    """Verify non-root UID, cap_drop ALL, seccomp, read_only, and secret filtering."""
    seccomp = tmp_path / "seccomp.json"
    seccomp.write_text(json.dumps({"defaultAction": "SCMP_ACT_ERRNO"}), "utf-8")
    spec = SandboxSpec(
        image="manus-sandbox:v1",
        limits=ResourceLimits(
            cpu_cores=2.0, memory_mb=512, disk_mb=1024, pids_limit=64
        ),
        network=NetworkPolicy(mode="restricted_public"),
        env={
            "SAFE_VAR": "123",
            "OPENAI_API_KEY": "sk-secret",
            "DATABASE_URL": "postgres://leak",
            "JWT_SECRET": "topsecret",
        },
    )
    kw = build_docker_run_kwargs(
        "sbx_1234567890abcdef",
        "task_1",
        spec,
        auth_token="tok-abc",
        seccomp_path=seccomp,
    )
    assert kw["user"] == "10001:10001"
    assert kw["cap_drop"] == ["ALL"]
    assert kw["read_only"] is True
    assert "no-new-privileges:true" in kw["security_opt"]
    assert any(s.startswith("seccomp=") for s in kw["security_opt"])
    assert "noexec" in kw["tmpfs"]["/tmp"]
    assert kw["tmpfs"]["/workspace"] == "rw,nosuid,nodev,size=1024m"
    assert kw["nano_cpus"] == 2_000_000_000
    assert kw["mem_limit"] == "512m"
    assert kw["memswap_limit"] == "512m"
    assert kw["pids_limit"] == 64
    assert kw["network"] == "manus_sandbox_net"
    assert kw["environment"]["SAFE_VAR"] == "123"
    assert kw["environment"]["SANDBOX_AUTH_TOKEN"] == "tok-abc"
    assert kw["environment"]["SANDBOX_ID"] == "sbx_1234567890abcdef"
    for leaked in ("OPENAI_API_KEY", "DATABASE_URL", "JWT_SECRET"):
        assert leaked not in kw["environment"]


def test_build_docker_run_kwargs_network_mode_none(tmp_path: Path) -> None:
    """network.mode='none' compiles to Docker network_mode='none'."""
    spec = SandboxSpec(image="img:v1", network=NetworkPolicy(mode="none"))
    kw = build_docker_run_kwargs(
        "sbx_none_1", "task_2", spec, seccomp_path=tmp_path / "missing.json"
    )
    assert kw["network_mode"] == "none"
    assert "network" not in kw


async def test_docker_provider_lifecycle_with_mock_client(
    tmp_path: Path, test_settings: Settings
) -> None:
    """DockerProvider runs create, exec_raw, get_endpoint, list, stop, start, delete."""
    seccomp = tmp_path / "seccomp.json"
    seccomp.write_text('{"defaultAction":"SCMP_ACT_ALLOW"}', "utf-8")
    client = FakeDockerClient()
    provider = DockerProvider(
        settings=test_settings, docker_client=client, seccomp_path=seccomp
    )

    info = await provider.create("task_42", SandboxSpec(image="manus-sandbox:test"))
    sid = str(info.id)
    assert info.provider == "docker"
    assert info.status == SandboxStatus.ready
    assert info.endpoint == "http://127.0.0.1:49152"
    assert client.last_run_kwargs is not None
    assert client.last_run_kwargs["cap_drop"] == ["ALL"]
    env = client.last_run_kwargs["environment"]
    sec = test_settings.sandbox.token_secret
    master = sec.get_secret_value() if sec else ""
    expected = derive_sandbox_auth_secret(sid, master_secret=master)
    assert env["SANDBOX_AUTH_TOKEN"] == expected
    assert env["SANDBOX_AUTH_TOKEN"] != master
    assert env["SANDBOX_ID"] == sid

    assert await provider.get_endpoint(sid) == "http://127.0.0.1:49152"
    assert len(await provider.list()) == 1

    res = await provider.exec_raw(sid, ExecRequest(command="echo hi"))
    assert res.exit_code == 0 and res.stdout == "ok-out\n" and res.stderr == "ok-err\n"

    stopped = await provider.stop(sid)
    assert stopped.status == SandboxStatus.stopped
    started = await provider.start(sid)
    assert started.status == SandboxStatus.ready

    await provider.delete(sid)
    assert client.by_id["ctr_abc123"].removed_flags == {"force": True, "v": True}
    with pytest.raises(SandboxProviderError, match="Container not found"):
        await provider.get_endpoint(sid)
