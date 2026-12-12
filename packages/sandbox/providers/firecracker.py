"""Firecracker microVM SandboxProvider communicating with a host agent API.

Callers: Sandbox provider registry when SANDBOX_PROVIDER=firecracker.
Constraints: Uses injectable FirecrackerAgentClient or httpx transport; offline safe.
"""

from __future__ import annotations

import importlib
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
from packages.sandbox.network_policy import validate_network_policy
from packages.sandbox.providers.base import SandboxProviderError

DEFAULT_AGENT_URL = "http://127.0.0.1:9090"


@runtime_checkable
class FirecrackerAgentClient(Protocol):
    """Protocol for Firecracker host-agent microVM lifecycle and exec calls."""

    async def create_vm(self, vm_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Boot a Firecracker microVM with the given machine configuration."""
        ...

    async def start_vm(self, vm_id: str) -> dict[str, Any]:
        """Resume or start a paused/stopped microVM."""
        ...

    async def stop_vm(self, vm_id: str) -> dict[str, Any]:
        """Pause/stop a running microVM while preserving rootfs overlay."""
        ...

    async def delete_vm(self, vm_id: str) -> None:
        """Terminate and clean up a microVM and its tap/vsock resources."""
        ...

    async def exec_vm(self, vm_id: str, request: ExecRequest) -> ExecResult:
        """Execute a command inside the microVM via vsock toolserver."""
        ...


@dataclass(slots=True)
class _InMemoryAgentClient:
    """Offline in-memory Firecracker host agent for tests without KVM."""

    vms: dict[str, dict[str, Any]] = field(default_factory=dict)

    async def create_vm(self, vm_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.vms[vm_id] = {"state": "running", "config": payload}
        return {"vm_id": vm_id, "endpoint": f"http://fc-{vm_id[:10]}.local:8081"}

    async def start_vm(self, vm_id: str) -> dict[str, Any]:
        if vm_id not in self.vms:
            raise SandboxProviderError(f"Firecracker VM not found: {vm_id}")
        self.vms[vm_id]["state"] = "running"
        return {"vm_id": vm_id, "endpoint": f"http://fc-{vm_id[:10]}.local:8081"}

    async def stop_vm(self, vm_id: str) -> dict[str, Any]:
        if vm_id not in self.vms:
            raise SandboxProviderError(f"Firecracker VM not found: {vm_id}")
        self.vms[vm_id]["state"] = "stopped"
        return {"vm_id": vm_id, "state": "stopped"}

    async def delete_vm(self, vm_id: str) -> None:
        self.vms.pop(vm_id, None)

    async def exec_vm(self, vm_id: str, request: ExecRequest) -> ExecResult:
        vm = self.vms.get(vm_id)
        if vm is None or vm.get("state") != "running":
            raise SandboxProviderError(f"Firecracker VM {vm_id} is not running")
        return ExecResult(exit_code=0, stdout="", stderr="", duration_ms=1)


class HttpFirecrackerAgentClient:
    """HTTP client adapter talking to the host Firecracker agent via httpx."""

    def __init__(
        self,
        base_url: str = DEFAULT_AGENT_URL,
        *,
        transport: Any = None,
        timeout_s: float = 30.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._transport = transport
        self._timeout_s = timeout_s

    async def _req(
        self, method: str, path: str, *, json_body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        httpx = importlib.import_module("httpx")
        kwargs: dict[str, Any] = {
            "base_url": self._base_url,
            "timeout": self._timeout_s,
        }
        if self._transport is not None:
            kwargs["transport"] = self._transport
        async with httpx.AsyncClient(**kwargs) as client:
            resp = await client.request(method, path, json=json_body)
        if resp.status_code >= 400:
            raise SandboxProviderError(
                f"Firecracker agent {method} {path} failed ({resp.status_code})"
            )
        return dict(resp.json()) if resp.content else {}

    async def create_vm(self, vm_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._req("POST", f"/vms/{vm_id}", json_body=payload)

    async def start_vm(self, vm_id: str) -> dict[str, Any]:
        return await self._req("POST", f"/vms/{vm_id}/start")

    async def stop_vm(self, vm_id: str) -> dict[str, Any]:
        return await self._req("POST", f"/vms/{vm_id}/stop")

    async def delete_vm(self, vm_id: str) -> None:
        await self._req("DELETE", f"/vms/{vm_id}")

    async def exec_vm(self, vm_id: str, request: ExecRequest) -> ExecResult:
        data = await self._req(
            "POST", f"/vms/{vm_id}/exec", json_body=request.model_dump()
        )
        return ExecResult.model_validate(data)


class FirecrackerProvider:
    """Firecracker microVM SandboxProvider backed by a host agent API."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        agent_client: FirecrackerAgentClient | None = None,
        agent_url: str | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        if agent_client is not None:
            self._client: FirecrackerAgentClient = agent_client
        elif agent_url and agent_url.strip():
            self._client = HttpFirecrackerAgentClient(agent_url.strip())
        elif self._settings.app_env == "production":
            raise SandboxProviderError(
                "FirecrackerProvider requires agent_client or agent_url in production"
            )
        else:
            self._client = _InMemoryAgentClient()
        self._sandboxes: dict[str, SandboxInfo] = {}

    def _require(self, sandbox_id: str) -> SandboxInfo:
        info = self._sandboxes.get(sandbox_id)
        if info is None:
            raise SandboxProviderError(f"Firecracker sandbox not found: {sandbox_id}")
        return info

    async def create(self, task_id: str, spec: SandboxSpec) -> SandboxInfo:
        """Provision a Firecracker microVM with strict network policy."""
        _ = self._settings.sandbox
        validated_net = validate_network_policy(spec.network)
        sid = new_ulid()
        vm_id = f"fc-{sid[:12].lower()}"
        payload: dict[str, Any] = {
            "task_id": task_id,
            "image": spec.image,
            "vcpu_count": max(1, round(spec.limits.cpu_cores)),
            "mem_size_mib": max(128, spec.limits.memory_mb),
            "disk_size_mib": max(512, spec.limits.disk_mb),
            "env": {**spec.env, "MPLBACKEND": "Agg"},
            "network": validated_net.model_dump(),
        }
        res = await self._client.create_vm(vm_id, payload)
        endpoint = str(res.get("endpoint") or f"http://{vm_id}.local:8081")
        now = datetime.now(UTC)
        info = SandboxInfo(
            id=SandboxId(sid),
            task_id=TaskId(task_id),
            provider="firecracker",
            external_id=vm_id,
            status=SandboxStatus.ready,
            endpoint=endpoint,
            created_at=now,
            expires_at=now + timedelta(seconds=SANDBOX_HARD_TTL_SECONDS),
        )
        self._sandboxes[sid] = info
        return info

    async def start(self, sandbox_id: str) -> SandboxInfo:
        """Start/resume an existing Firecracker microVM."""
        info = self._require(sandbox_id)
        res = await self._client.start_vm(info.external_id)
        endpoint = str(res.get("endpoint") or f"http://{info.external_id}.local:8081")
        updated = info.model_copy(
            update={"status": SandboxStatus.ready, "endpoint": endpoint}
        )
        self._sandboxes[sandbox_id] = updated
        return updated

    async def stop(self, sandbox_id: str) -> SandboxInfo:
        """Stop a Firecracker microVM while preserving its disk overlay."""
        info = self._require(sandbox_id)
        await self._client.stop_vm(info.external_id)
        updated = info.model_copy(
            update={"status": SandboxStatus.stopped, "endpoint": None}
        )
        self._sandboxes[sandbox_id] = updated
        return updated

    async def delete(self, sandbox_id: str) -> None:
        """Terminate and clean up the Firecracker microVM."""
        info = self._sandboxes.pop(sandbox_id, None)
        if info is None:
            raise SandboxProviderError(f"Firecracker sandbox not found: {sandbox_id}")
        await self._client.delete_vm(info.external_id)

    async def exec_raw(self, sandbox_id: str, request: ExecRequest) -> ExecResult:
        """Execute a raw command inside the microVM."""
        info = self._require(sandbox_id)
        if info.status != SandboxStatus.ready:
            raise SandboxProviderError(
                f"Firecracker sandbox {sandbox_id} is {info.status.value}, not ready"
            )
        return await self._client.exec_vm(info.external_id, request)

    async def get_endpoint(self, sandbox_id: str) -> str | None:
        """Return microVM toolserver endpoint if ready, else None."""
        return self._require(sandbox_id).endpoint

    async def list(self) -> list[SandboxInfo]:
        """List all tracked Firecracker microVM sandboxes."""
        return list(self._sandboxes.values())


__all__ = [
    "DEFAULT_AGENT_URL",
    "FirecrackerAgentClient",
    "FirecrackerProvider",
    "HttpFirecrackerAgentClient",
]
