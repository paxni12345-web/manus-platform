"""Hardened local Docker SandboxProvider enforcing ADR-005 container isolation.

Callers: Sandbox provider registry, SandboxManager, pool, and security tests.
Constraints: Uses non-root UID 10001, cap_drop ALL, seccomp, read-only rootfs, limits.
"""

from __future__ import annotations

import asyncio
import importlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast

from packages.config import Settings, get_settings
from packages.config.limits import SANDBOX_HARD_TTL_SECONDS
from packages.contracts.common import SandboxId, TaskId, new_ulid
from packages.contracts.sandbox import (
    ExecRequest,
    ExecResult,
    ResourceLimits,
    SandboxInfo,
    SandboxSpec,
    SandboxStatus,
)
from packages.sandbox.providers.base import SandboxProviderError
from packages.sandbox.tokens import derive_sandbox_auth_secret

CONTAINER_TOOLSERVER_PORT = 8081
SANDBOX_UID_GID = "10001:10001"
DEFAULT_SECCOMP_PATH = Path(__file__).resolve().parent.parent / "image" / "seccomp.json"
_BLOCKED = frozenset(
    {"SECRET", "PASSWORD", "TOKEN", "API_KEY", "DATABASE_URL", "REDIS_URL", "SEARXNG"}
)


def _filter_sandbox_env(env: dict[str, str], auth_token: str) -> dict[str, str]:
    clean = {k: v for k, v in env.items() if not any(b in k.upper() for b in _BLOCKED)}
    clean["SANDBOX_WORKSPACE_ROOT"] = "/workspace"
    clean["TOOLSERVER_PORT"] = str(CONTAINER_TOOLSERVER_PORT)
    clean["MPLBACKEND"] = "Agg"
    if auth_token:
        clean["SANDBOX_AUTH_TOKEN"] = auth_token
    return clean


def _resolve_limits(spec: SandboxSpec) -> ResourceLimits:
    try:
        mod = importlib.import_module("packages.sandbox.resource_limits")
        if callable(fn := getattr(mod, "resolve_resource_limits", None)):
            return cast(ResourceLimits, fn(spec.limits))
    except ImportError:
        pass
    return spec.limits


def build_docker_run_kwargs(
    sandbox_id: str,
    task_id: str,
    spec: SandboxSpec,
    *,
    auth_token: str = "",
    network_name: str = "manus_sandbox_net",
    seccomp_path: Path = DEFAULT_SECCOMP_PATH,
) -> dict[str, Any]:
    """Build hardened docker containers.create/run keyword arguments (ADR-005)."""
    from packages.sandbox.network_policy import build_provider_network_spec

    lim = _resolve_limits(spec)
    net = build_provider_network_spec(
        spec.network, provider="docker", network_name=network_name
    )
    sec_opt = ["no-new-privileges:true"]
    if seccomp_path.is_file():
        prof = json.dumps(
            json.loads(seccomp_path.read_text("utf-8")), separators=(",", ":")
        )
        sec_opt.append(f"seccomp={prof}")
    net_key, net_val = (
        ("network_mode", "none")
        if net.internal_only
        else ("network", net.docker_network_name)
    )
    env = _filter_sandbox_env(spec.env, auth_token)
    env["SANDBOX_ID"] = sandbox_id
    return {
        "image": spec.image,
        "name": f"manus-sbx-{sandbox_id[:16]}",
        "detach": True,
        "user": SANDBOX_UID_GID,
        "cap_drop": ["ALL"],
        "security_opt": sec_opt,
        "read_only": True,
        "tmpfs": {
            "/" + "tmp": "rw,noexec,nosuid,nodev,size=512m",
            "/workspace": f"rw,nosuid,nodev,size={lim.disk_mb}m",
        },
        "nano_cpus": max(100_000_000, int(lim.cpu_cores * 1_000_000_000)),
        "mem_limit": f"{lim.memory_mb}m",
        "memswap_limit": f"{lim.memory_mb}m",
        "pids_limit": lim.pids_limit,
        "ports": {f"{CONTAINER_TOOLSERVER_PORT}/tcp": ("127.0.0.1", 0)},
        "environment": env,
        "labels": {
            "manus.managed": "true",
            "manus.sandbox_id": sandbox_id,
            "manus.task_id": task_id,
            "manus.provider": "docker",
        },
        net_key: net_val,
    }


def _extract_endpoint(container: Any) -> str | None:
    net_cfg = (getattr(container, "attrs", {}) or {}).get("NetworkSettings", {})
    bindings = net_cfg.get("Ports", {}).get(f"{CONTAINER_TOOLSERVER_PORT}/tcp") or []
    if bindings and isinstance(bindings, list) and (hp := bindings[0].get("HostPort")):
        return f"http://127.0.0.1:{hp}"
    return None


class DockerProvider:
    """Hardened local Docker sandbox backend implementing SandboxProvider."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        docker_client: Any = None,
        seccomp_path: Path = DEFAULT_SECCOMP_PATH,
    ) -> None:
        self._settings = settings or get_settings()
        self._client = docker_client
        self._seccomp_path = seccomp_path
        self._known: dict[str, SandboxInfo] = {}

    def _docker(self) -> Any:
        if self._client is None:
            try:
                self._client = importlib.import_module("docker").from_env()
            except Exception as exc:
                raise SandboxProviderError(f"Docker SDK unavailable: {exc}") from exc
        return self._client

    def _to_info(
        self, container: Any, status: SandboxStatus | None = None
    ) -> SandboxInfo:
        labels = getattr(container, "labels", {}) or {}
        sid = str(labels.get("manus.sandbox_id") or getattr(container, "id", ""))
        tid = str(labels.get("manus.task_id") or sid)
        running = str(getattr(container, "status", "")).lower() == "running"
        res_st = status or (SandboxStatus.ready if running else SandboxStatus.stopped)
        now = datetime.now(UTC)
        prev = self._known.get(sid)
        ttl = timedelta(seconds=SANDBOX_HARD_TTL_SECONDS)
        exp = prev.expires_at if prev else now + ttl
        return SandboxInfo(
            id=SandboxId(sid),
            task_id=TaskId(tid),
            provider="docker",
            external_id=str(getattr(container, "id", sid)),
            status=res_st,
            endpoint=_extract_endpoint(container),
            created_at=prev.created_at if prev else now,
            expires_at=exp,
        )

    async def _get(self, sandbox_id: str) -> Any:
        ext = prev.external_id if (prev := self._known.get(sandbox_id)) else sandbox_id
        try:
            return await asyncio.to_thread(self._docker().containers.get, ext)
        except Exception as exc:
            raise SandboxProviderError(f"Container not found: {sandbox_id}") from exc

    async def _power(self, sid: str, op: str, target: SandboxStatus) -> SandboxInfo:
        container = await self._get(sid)
        kw: dict[str, Any] = {"timeout": 5} if op == "stop" else {}
        await asyncio.to_thread(getattr(container, op), **kw)
        await asyncio.to_thread(container.reload)
        info = self._to_info(container, status=target)
        self._known[sid] = info
        return info

    async def create(self, task_id: str, spec: SandboxSpec) -> SandboxInfo:
        """Provision and start an isolated hardened sandbox container."""
        sid = new_ulid()
        sec = self._settings.sandbox.token_secret
        master = sec.get_secret_value() if sec else ""
        auth_token = (
            derive_sandbox_auth_secret(sid, master_secret=master) if master else ""
        )
        kwargs = build_docker_run_kwargs(
            sid,
            task_id,
            spec,
            auth_token=auth_token,
            network_name=self._settings.sandbox.docker_network,
            seccomp_path=self._seccomp_path,
        )
        try:
            container = await asyncio.to_thread(self._docker().containers.run, **kwargs)
            await asyncio.to_thread(container.reload)
        except Exception as exc:
            raise SandboxProviderError(f"Docker create failed: {exc}") from exc
        info = self._to_info(container, status=SandboxStatus.ready)
        self._known[sid] = info
        return info

    async def start(self, sandbox_id: str) -> SandboxInfo:
        """Start an existing stopped sandbox container."""
        return await self._power(sandbox_id, "start", SandboxStatus.ready)

    async def stop(self, sandbox_id: str) -> SandboxInfo:
        """Stop a running sandbox container gracefully."""
        return await self._power(sandbox_id, "stop", SandboxStatus.stopped)

    async def delete(self, sandbox_id: str) -> None:
        """Force-remove a sandbox container and clean tracking state."""
        container = await self._get(sandbox_id)
        await asyncio.to_thread(container.remove, force=True, v=True)
        self._known.pop(sandbox_id, None)

    async def exec_raw(self, sandbox_id: str, request: ExecRequest) -> ExecResult:
        """Execute a raw shell command inside the running container."""
        container = await self._get(sandbox_id)
        cmd = ["/bin/bash", "-lc", request.command]
        res = await asyncio.to_thread(
            container.exec_run,
            cmd,
            workdir=request.cwd,
            environment=request.env or None,
            demux=True,
        )
        out = res.output
        out_b, err_b = out if isinstance(out, tuple) else (out, b"")
        return ExecResult(
            exit_code=int(res.exit_code or 0),
            stdout=(out_b or b"").decode("utf-8", "replace"),
            stderr=(err_b or b"").decode("utf-8", "replace"),
            session_id=request.session_id,
        )

    async def get_endpoint(self, sandbox_id: str) -> str | None:
        """Return localhost mapped ToolServer URL for the sandbox if running."""
        container = await self._get(sandbox_id)
        await asyncio.to_thread(container.reload)
        return _extract_endpoint(container)

    async def list(self) -> list[SandboxInfo]:
        """List all Manus-managed Docker sandbox containers."""
        list_fn = self._docker().containers.list
        flt = {"label": "manus.managed=true"}
        items = await asyncio.to_thread(list_fn, all=True, filters=flt)
        return [self._to_info(c) for c in items]
