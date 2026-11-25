"""Self-hosted Docker + gVisor (runsc) SandboxProvider.

Callers: Sandbox provider registry when SANDBOX_PROVIDER=gvisor_docker.
Constraints: Uses injectable DockerRuntimeClient or offline store; zero live Docker.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol, runtime_checkable

from packages.config import Settings, get_settings
from packages.config.limits import SANDBOX_HARD_TTL_SECONDS
from packages.contracts.common import SandboxId, TaskId, new_ulid
from packages.contracts.sandbox import (
    ExecRequest,
    ExecResult,
    SandboxInfo,
    SandboxSpec,
    SandboxStatus,
)
from packages.sandbox.network_policy import build_provider_network_spec
from packages.sandbox.providers.base import SandboxProviderError

GVISOR_RUNTIME_NAME = "runsc"


@runtime_checkable
class DockerRuntimeClient(Protocol):
    """Protocol for container lifecycle operations using the runsc runtime."""

    async def create_container(
        self, name: str, config: dict[str, Any]
    ) -> dict[str, Any]:
        """Create and start a container with the provided runsc config."""
        ...

    async def start_container(self, container_id: str) -> None:
        """Start an existing stopped container."""
        ...

    async def stop_container(self, container_id: str) -> None:
        """Stop a running container."""
        ...

    async def remove_container(self, container_id: str) -> None:
        """Remove a container and its anonymous volumes."""
        ...

    async def exec_container(
        self, container_id: str, request: ExecRequest
    ) -> ExecResult:
        """Execute a command inside a running container."""
        ...


@dataclass(slots=True)
class _InMemoryDockerClient:
    """Offline in-memory Docker+runsc client for unit tests and dry runs."""

    containers: dict[str, dict[str, Any]] = field(default_factory=dict)

    async def create_container(
        self, name: str, config: dict[str, Any]
    ) -> dict[str, Any]:
        cid = f"runsc-{name}"
        self.containers[cid] = {"state": "running", "config": config}
        return {"id": cid, "endpoint": f"http://{name}.gvisor.local:8081"}

    async def start_container(self, container_id: str) -> None:
        if container_id not in self.containers:
            raise SandboxProviderError(f"Container not found: {container_id}")
        self.containers[container_id]["state"] = "running"

    async def stop_container(self, container_id: str) -> None:
        if container_id not in self.containers:
            raise SandboxProviderError(f"Container not found: {container_id}")
        self.containers[container_id]["state"] = "stopped"

    async def remove_container(self, container_id: str) -> None:
        self.containers.pop(container_id, None)

    async def exec_container(
        self, container_id: str, request: ExecRequest
    ) -> ExecResult:
        c = self.containers.get(container_id)
        if c is None or c.get("state") != "running":
            raise SandboxProviderError(f"Container {container_id} is not running")
        return ExecResult(exit_code=0, stdout="", stderr="", duration_ms=1)


def build_gvisor_container_config(
    task_id: str,
    spec: SandboxSpec,
    *,
    runtime: str = GVISOR_RUNTIME_NAME,
) -> dict[str, Any]:
    """Build hardened Docker container configuration with gVisor runsc runtime."""
    net_spec = build_provider_network_spec(spec.network, provider="gvisor_docker")
    return {
        "image": spec.image,
        "runtime": runtime,
        "user": "10001:10001",
        "read_only": True,
        "cap_drop": ["ALL"],
        "security_opt": ["no-new-privileges:true"],
        "pids_limit": spec.limits.pids_limit,
        "mem_limit": f"{spec.limits.memory_mb}m",
        "nano_cpus": int(spec.limits.cpu_cores * 1_000_000_000),
        "network": net_spec.docker_network_name,
        "network_disabled": net_spec.internal_only,
        "env": {**spec.env, "MPLBACKEND": "Agg"},
        "labels": {"manus.task_id": task_id, "manus.runtime": runtime},
    }


class GVisorDockerProvider:
    """Self-hosted Docker + gVisor (runsc) SandboxProvider."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        client: DockerRuntimeClient | None = None,
        runtime: str = GVISOR_RUNTIME_NAME,
    ) -> None:
        self._settings = settings or get_settings()
        self._client: DockerRuntimeClient = client or _InMemoryDockerClient()
        self._runtime = runtime
        self._sandboxes: dict[str, SandboxInfo] = {}

    def _require(self, sandbox_id: str) -> SandboxInfo:
        info = self._sandboxes.get(sandbox_id)
        if info is None:
            raise SandboxProviderError(f"gVisor Docker sandbox not found: {sandbox_id}")
        return info

    async def create(self, task_id: str, spec: SandboxSpec) -> SandboxInfo:
        """Create and start a Docker container using the runsc gVisor runtime."""
        _ = self._settings.sandbox
        sid = new_ulid()
        name = f"manus-runsc-{sid[:12].lower()}"
        cfg = build_gvisor_container_config(task_id, spec, runtime=self._runtime)
        res = await self._client.create_container(name, cfg)
        cid = str(res.get("id") or f"runsc-{name}")
        endpoint = str(res.get("endpoint") or f"http://{name}.gvisor.local:8081")
        now = datetime.now(UTC)
        info = SandboxInfo(
            id=SandboxId(sid),
            task_id=TaskId(task_id),
            provider="gvisor_docker",
            external_id=cid,
            status=SandboxStatus.ready,
            endpoint=endpoint,
            created_at=now,
            expires_at=now + timedelta(seconds=SANDBOX_HARD_TTL_SECONDS),
        )
        self._sandboxes[sid] = info
        return info

    async def start(self, sandbox_id: str) -> SandboxInfo:
        """Start a stopped gVisor container."""
        info = self._require(sandbox_id)
        await self._client.start_container(info.external_id)
        name = f"manus-runsc-{sandbox_id[:12].lower()}"
        updated = info.model_copy(
            update={
                "status": SandboxStatus.ready,
                "endpoint": f"http://{name}.gvisor.local:8081",
            }
        )
        self._sandboxes[sandbox_id] = updated
        return updated

    async def stop(self, sandbox_id: str) -> SandboxInfo:
        """Stop a running gVisor container while preserving its filesystem."""
        info = self._require(sandbox_id)
        await self._client.stop_container(info.external_id)
        updated = info.model_copy(
            update={"status": SandboxStatus.stopped, "endpoint": None}
        )
        self._sandboxes[sandbox_id] = updated
        return updated

    async def delete(self, sandbox_id: str) -> None:
        """Remove the gVisor container permanently."""
        info = self._sandboxes.pop(sandbox_id, None)
        if info is None:
            raise SandboxProviderError(f"gVisor Docker sandbox not found: {sandbox_id}")
        await self._client.remove_container(info.external_id)

    async def exec_raw(self, sandbox_id: str, request: ExecRequest) -> ExecResult:
        """Execute a raw command inside the gVisor container."""
        info = self._require(sandbox_id)
        if info.status != SandboxStatus.ready:
            raise SandboxProviderError(
                f"gVisor Docker sandbox {sandbox_id} is {info.status.value}, not ready"
            )
        return await self._client.exec_container(info.external_id, request)

    async def get_endpoint(self, sandbox_id: str) -> str | None:
        """Return container toolserver endpoint if ready, else None."""
        return self._require(sandbox_id).endpoint

    async def list(self) -> list[SandboxInfo]:
        """List all tracked gVisor Docker sandboxes."""
        return list(self._sandboxes.values())


__all__ = [
    "DockerRuntimeClient",
    "GVISOR_RUNTIME_NAME",
    "GVisorDockerProvider",
    "build_gvisor_container_config",
]
