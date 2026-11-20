"""Optional remote E2B SandboxProvider plugin using lazy httpx REST API calls.

Callers: Sandbox provider registry when SANDBOX_PROVIDER=e2b (e.g. Render/serverless).
Constraints: ADR-005 optional backend; fails clearly when e2b_api_key is unconfigured.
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

DEFAULT_E2B_API_URL = "https://api.e2b.dev"


class E2BProvider:
    """Remote E2B sandbox provider implementing SandboxProvider via httpx."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        api_key: str | None = None,
        base_url: str = DEFAULT_E2B_API_URL,
        transport: Any = None,
    ) -> None:
        self._settings = settings or get_settings()
        cfg_secret = self._settings.sandbox.e2b_api_key
        resolved = (
            api_key
            if api_key is not None
            else (cfg_secret.get_secret_value() if cfg_secret is not None else "")
        )
        self._api_key = resolved
        self._base_url = base_url.rstrip("/")
        self._transport = transport
        self._known: dict[str, SandboxInfo] = {}

    def _require_key(self) -> str:
        if not self._api_key:
            raise SandboxProviderError("E2B_API_KEY is required for E2BProvider")
        return self._api_key

    async def _request(self, method: str, path: str, *, json_body: Any = None) -> Any:
        key = self._require_key()
        try:
            httpx = importlib.import_module("httpx")
        except ImportError as exc:
            raise SandboxProviderError(
                "httpx package is required for E2BProvider"
            ) from exc
        kwargs: dict[str, Any] = {
            "base_url": self._base_url,
            "headers": {"X-API-Key": key, "Accept": "application/json"},
            "timeout": 30.0,
        }
        if self._transport is not None:
            kwargs["transport"] = self._transport
        async with httpx.AsyncClient(**kwargs) as client:
            resp = await client.request(method, path, json=json_body)
        if resp.status_code >= 400:
            raise SandboxProviderError(
                f"E2B {method} {path} failed ({resp.status_code}): {resp.text}"
            )
        return resp.json() if resp.content else {}

    async def create(self, task_id: str, spec: SandboxSpec) -> SandboxInfo:
        """Create a remote E2B sandbox instance."""
        sid = new_ulid()
        payload = {
            "templateID": spec.image,
            "timeout": SANDBOX_HARD_TTL_SECONDS,
            "metadata": {"task_id": task_id, "sandbox_id": sid},
            "envVars": dict(spec.env),
        }
        data = await self._request("POST", "/sandboxes", json_body=payload)
        ext_id = str(data.get("sandboxID") or data.get("id") or sid)
        domain = str(data.get("clientID") or f"{ext_id}.e2b.dev")
        now = datetime.now(UTC)
        info = SandboxInfo(
            id=SandboxId(sid),
            task_id=TaskId(task_id),
            provider="e2b",
            external_id=ext_id,
            status=SandboxStatus.ready,
            endpoint=f"https://8081-{domain}",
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
        """Resume a paused E2B sandbox."""
        ext_id = self._ext_id(sandbox_id)
        await self._request("POST", f"/sandboxes/{ext_id}/resume")
        prev = self._known.get(sandbox_id)
        info = (
            prev.model_copy(update={"status": SandboxStatus.ready})
            if prev
            else SandboxInfo(
                id=SandboxId(sandbox_id),
                task_id=TaskId(sandbox_id),
                provider="e2b",
                external_id=ext_id,
                status=SandboxStatus.ready,
                created_at=datetime.now(UTC),
            )
        )
        self._known[sandbox_id] = info
        return info

    async def stop(self, sandbox_id: str) -> SandboxInfo:
        """Pause a running E2B sandbox."""
        ext_id = self._ext_id(sandbox_id)
        await self._request("POST", f"/sandboxes/{ext_id}/pause")
        prev = self._known.get(sandbox_id)
        info = (
            prev.model_copy(update={"status": SandboxStatus.stopped})
            if prev
            else SandboxInfo(
                id=SandboxId(sandbox_id),
                task_id=TaskId(sandbox_id),
                provider="e2b",
                external_id=ext_id,
                status=SandboxStatus.stopped,
                created_at=datetime.now(UTC),
            )
        )
        self._known[sandbox_id] = info
        return info

    async def delete(self, sandbox_id: str) -> None:
        """Kill and delete the remote E2B sandbox."""
        ext_id = self._ext_id(sandbox_id)
        await self._request("DELETE", f"/sandboxes/{ext_id}")
        self._known.pop(sandbox_id, None)

    async def exec_raw(self, sandbox_id: str, request: ExecRequest) -> ExecResult:
        """Execute a command via the E2B sandbox command API."""
        ext_id = self._ext_id(sandbox_id)
        data = await self._request(
            "POST",
            f"/sandboxes/{ext_id}/commands",
            json_body={
                "cmd": request.command,
                "cwd": request.cwd,
                "timeout": request.timeout_s,
                "envs": request.env,
            },
        )
        return ExecResult(
            exit_code=int(data.get("exitCode", 0)),
            stdout=str(data.get("stdout", "")),
            stderr=str(data.get("stderr", "")),
            session_id=request.session_id,
        )

    async def get_endpoint(self, sandbox_id: str) -> str | None:
        """Return remote HTTPS endpoint URL if known and ready."""
        info = self._known.get(sandbox_id)
        return info.endpoint if info and info.status == SandboxStatus.ready else None

    async def list(self) -> list[SandboxInfo]:
        """List known E2B sandboxes tracked by this provider instance."""
        return list(self._known.values())


__all__ = ["DEFAULT_E2B_API_URL", "E2BProvider"]
