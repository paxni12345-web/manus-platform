"""Optional remote Fly Machines SandboxProvider plugin using lazy httpx calls.

Callers: Sandbox provider registry when SANDBOX_PROVIDER=fly.
Constraints: ADR-005 optional backend; fails clearly when fly credentials missing.
"""

from __future__ import annotations

import importlib
from datetime import UTC, datetime, timedelta
from typing import Any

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
from packages.sandbox.providers.base import SandboxProviderError

DEFAULT_FLY_API_URL = "https://api.machines.dev"


class FlyProvider:
    """Remote Fly Machines sandbox provider implementing SandboxProvider via httpx."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        api_token: str | None = None,
        app_name: str | None = None,
        base_url: str = DEFAULT_FLY_API_URL,
        transport: Any = None,
    ) -> None:
        self._settings = settings or get_settings()
        cfg_tok = self._settings.sandbox.fly_api_token
        self._api_token = (
            api_token
            if api_token is not None
            else (cfg_tok.get_secret_value() if cfg_tok is not None else "")
        )
        self._app_name = app_name or self._settings.sandbox.fly_app_name or ""
        self._base_url = base_url.rstrip("/")
        self._transport = transport
        self._known: dict[str, SandboxInfo] = {}

    def _require_creds(self) -> tuple[str, str]:
        if not self._api_token or not self._app_name:
            raise SandboxProviderError(
                "FLY_API_TOKEN and FLY_APP_NAME are required for FlyProvider"
            )
        return self._api_token, self._app_name

    async def _request(self, method: str, path: str, *, json_body: Any = None) -> Any:
        token, _ = self._require_creds()
        try:
            httpx = importlib.import_module("httpx")
        except ImportError as exc:
            raise SandboxProviderError(
                "httpx package is required for FlyProvider"
            ) from exc
        kwargs: dict[str, Any] = {
            "base_url": self._base_url,
            "headers": {
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            },
            "timeout": 30.0,
        }
        if self._transport is not None:
            kwargs["transport"] = self._transport
        async with httpx.AsyncClient(**kwargs) as client:
            resp = await client.request(method, path, json=json_body)
        if resp.status_code >= 400:
            raise SandboxProviderError(
                f"Fly {method} {path} failed ({resp.status_code}): {resp.text}"
            )
        return resp.json() if resp.content else {}

    async def create(self, task_id: str, spec: SandboxSpec) -> SandboxInfo:
        """Create and start a remote Fly Machine sandbox."""
        _, app = self._require_creds()
        sid = new_ulid()
        cpus = max(1, round(spec.limits.cpu_cores))
        mem_mb = max(256, spec.limits.memory_mb)
        body = {
            "name": f"manus-{sid[:12].lower()}",
            "config": {
                "image": spec.image,
                "env": {**spec.env, "MPLBACKEND": "Agg"},
                "guest": {"cpu_kind": "shared", "cpus": cpus, "memory_mb": mem_mb},
                "auto_destroy": True,
                "metadata": {"task_id": task_id, "sandbox_id": sid},
            },
        }
        data = await self._request("POST", f"/v1/apps/{app}/machines", json_body=body)
        ext_id = str(data.get("id") or sid)
        priv_ip = data.get("private_ip")
        endpoint = f"http://[{priv_ip}]:8081" if priv_ip else f"https://{app}.fly.dev"
        now = datetime.now(UTC)
        info = SandboxInfo(
            id=SandboxId(sid),
            task_id=TaskId(task_id),
            provider="fly",
            external_id=ext_id,
            status=SandboxStatus.ready,
            endpoint=endpoint,
            created_at=now,
            expires_at=now + timedelta(seconds=SANDBOX_HARD_TTL_SECONDS),
        )
        self._known[sid] = info
        return info

    def _ext_id(self, sandbox_id: str) -> str:
        return (
            self._known[sandbox_id].external_id
            if sandbox_id in self._known
            else sandbox_id
        )

    async def start(self, sandbox_id: str) -> SandboxInfo:
        """Start a stopped Fly Machine sandbox."""
        _, app = self._require_creds()
        ext_id = self._ext_id(sandbox_id)
        await self._request("POST", f"/v1/apps/{app}/machines/{ext_id}/start")
        prev = self._known.get(sandbox_id)
        info = (
            prev.model_copy(update={"status": SandboxStatus.ready})
            if prev
            else SandboxInfo(
                id=SandboxId(sandbox_id),
                task_id=TaskId(sandbox_id),
                provider="fly",
                external_id=ext_id,
                status=SandboxStatus.ready,
                created_at=datetime.now(UTC),
            )
        )
        self._known[sandbox_id] = info
        return info

    async def stop(self, sandbox_id: str) -> SandboxInfo:
        """Stop a running Fly Machine sandbox."""
        _, app = self._require_creds()
        ext_id = self._ext_id(sandbox_id)
        await self._request("POST", f"/v1/apps/{app}/machines/{ext_id}/stop")
        prev = self._known.get(sandbox_id)
        info = (
            prev.model_copy(update={"status": SandboxStatus.stopped})
            if prev
            else SandboxInfo(
                id=SandboxId(sandbox_id),
                task_id=TaskId(sandbox_id),
                provider="fly",
                external_id=ext_id,
                status=SandboxStatus.stopped,
                created_at=datetime.now(UTC),
            )
        )
        self._known[sandbox_id] = info
        return info

    async def delete(self, sandbox_id: str) -> None:
        """Force-delete a Fly Machine sandbox."""
        _, app = self._require_creds()
        ext_id = self._ext_id(sandbox_id)
        await self._request("DELETE", f"/v1/apps/{app}/machines/{ext_id}?force=true")
        self._known.pop(sandbox_id, None)

    async def exec_raw(self, sandbox_id: str, request: ExecRequest) -> ExecResult:
        """Execute a shell command inside a Fly Machine."""
        _, app = self._require_creds()
        ext_id = self._ext_id(sandbox_id)
        data = await self._request(
            "POST",
            f"/v1/apps/{app}/machines/{ext_id}/exec",
            json_body={
                "command": ["/bin/bash", "-lc", request.command],
                "timeout": request.timeout_s,
            },
        )
        return ExecResult(
            exit_code=int(data.get("exit_code", 0)),
            stdout=str(data.get("stdout", "")),
            stderr=str(data.get("stderr", "")),
            session_id=request.session_id,
        )

    async def get_endpoint(self, sandbox_id: str) -> str | None:
        """Return Fly Machine endpoint URL if ready."""
        info = self._known.get(sandbox_id)
        return info.endpoint if info and info.status == SandboxStatus.ready else None

    async def list(self) -> list[SandboxInfo]:
        """List tracked Fly Machine sandboxes."""
        return list(self._known.values())


__all__ = ["DEFAULT_FLY_API_URL", "FlyProvider"]
