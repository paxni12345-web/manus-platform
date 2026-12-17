"""Async SandboxManager coordinating lazy creation, DB leases, and ToolServer RPC.

Callers: Worker tools, API sandbox routes. Constraints: per-task Lock, lazy DB/HTTP.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol, runtime_checkable

from packages.config import Settings, get_settings
from packages.config.limits import SANDBOX_HARD_TTL_SECONDS
from packages.contracts.sandbox import (
    ExecRequest,
    ExecResult,
    SandboxInfo,
    SandboxSpec,
    SandboxStatus,
)
from packages.sandbox.client import ToolServerClient
from packages.sandbox.health import ProbeFn, wait_until_ready
from packages.sandbox.lifecycle import transition_status
from packages.sandbox.network_policy import validate_network_policy
from packages.sandbox.providers import create_provider
from packages.sandbox.providers.base import SandboxProvider, SandboxProviderError
from packages.sandbox.resource_limits import bound_exec_request, resolve_resource_limits
from packages.sandbox.tokens import (
    SandboxTokenManager,
    derive_sandbox_auth_secret,
    mint_sandbox_token,
)

_BROWSER = frozenset("screenshot navigate view click type scroll key console".split())
_INACTIVE = frozenset({SandboxStatus.stopped, SandboxStatus.deleted})
_DB_COLS = set("external_id provider status endpoint expires_at".split())


@runtime_checkable
class SandboxLeaseStore(Protocol):
    """Persistence contract matching SandboxRepository for sandbox lease tracking."""

    async def get_by_task(self, task_id: str) -> Any | None: ...
    async def create(self, *, external_id: str) -> Any: ...
    async def set_status(self, sandbox_id: str, status: SandboxStatus) -> Any: ...
    async def claim_warm(self, task_id: str) -> Any | None: ...


def _row_to_info(r: Any) -> SandboxInfo:
    def utc(v: datetime | None) -> datetime | None:
        return v.replace(tzinfo=UTC) if v and v.tzinfo is None else v

    ca = utc(getattr(r, "created_at", None)) or datetime.now(UTC)
    d: dict[str, Any] = {"endpoint": getattr(r, "endpoint", None), "created_at": ca}
    d.update(id=str(r.id), task_id=str(r.task_id or ""), provider=str(r.provider))
    d.update(external_id=str(r.external_id), status=str(r.status))
    d["expires_at"] = utc(getattr(r, "expires_at", None))
    return SandboxInfo.model_validate(d)


class SandboxManager:
    """Coordinator for task-scoped sandbox leases, lifecycle, and ToolServer RPC."""

    def __init__(
        self,
        *,
        provider: SandboxProvider | None = None,
        settings: Settings | None = None,
        lease_store: SandboxLeaseStore | None = None,
        uow_factory: Callable[[], AbstractAsyncContextManager[Any]] | None = None,
        default_spec: SandboxSpec | None = None,
        client_transport: Any = None,
        readiness_probe: ProbeFn | None = None,
        wait_ready: bool = True,
        ready_timeout_s: float = 30.0,
    ) -> None:
        cfg = settings or get_settings()
        self._provider = provider or create_provider(settings=cfg)
        self._store, self._uow_factory = lease_store, uow_factory
        self._spec = default_spec or SandboxSpec(image=cfg.sandbox.docker_image)
        sec = (
            cfg.sandbox.token_secret.get_secret_value().strip()
            if cfg.sandbox.token_secret
            else ""
        )
        self._secret = sec
        self._tokens = SandboxTokenManager(secret=sec) if sec else None
        self._transport, self._probe = client_transport, readiness_probe
        self._wait_ready, self._ready_timeout_s = wait_ready, ready_timeout_s
        self._locks: dict[str, asyncio.Lock] = {}
        self._active: dict[str, SandboxInfo] = {}
        self._clients: dict[str, ToolServerClient] = {}

    async def _db(self, op: str, *args: Any, **kw: Any) -> Any:
        if self._uow_factory is not None:
            async with self._uow_factory() as uow:
                return await getattr(uow.sandboxes, op)(*args, **kw)
        if self._store is not None:
            return await getattr(self._store, op)(*args, **kw)
        return None

    def _mint(self, sid: str, tid: str) -> str:
        if self._tokens is None:
            return ""
        derived = derive_sandbox_auth_secret(sid, master_secret=self._secret)
        return mint_sandbox_token(sid, tid, secret=derived)

    def get_client(
        self, info: SandboxInfo, *, task_id: str | None = None
    ) -> ToolServerClient:
        """Return cached authenticated ToolServerClient for sandbox."""
        if (cli := self._clients.get(sid := str(info.id))) is not None:
            return cli
        if not info.endpoint:
            raise SandboxProviderError(f"Sandbox {sid} has no endpoint")
        tok = self._mint(sid, task_id or str(info.task_id))
        cli = ToolServerClient(info.endpoint, auth_token=tok, transport=self._transport)
        return self._clients.setdefault(sid, cli)

    async def _await_ready(self, info: SandboxInfo, tid: str) -> None:
        http_chk = self._wait_ready and info.provider != "fake" and bool(info.endpoint)
        if not (self._probe or http_chk):
            return
        ep = info.endpoint or f"http://sandbox.local/{info.id}"
        kw: dict[str, Any] = dict(timeout_s=self._ready_timeout_s, probe=self._probe)
        kw.update(auth_token=self._mint(str(info.id), tid), transport=self._transport)
        await wait_until_ready(ep, **kw)

    async def _resume(self, row: Any, tid: str, *, ready: bool = False) -> SandboxInfo:
        info = _row_to_info(row)
        if info.status == SandboxStatus.stopped:
            info = await self._provider.start(str(info.id))
            await self._await_ready(info, tid)
        upd: dict[str, Any] = {"status": SandboxStatus.ready if ready else info.status}
        if not info.endpoint:
            upd["endpoint"] = await self._provider.get_endpoint(str(info.id))
        info = info.model_copy(update=upd)
        await self._db("set_status", str(info.id), info.status, endpoint=info.endpoint)
        self._active[tid] = info
        return info

    async def _provision(self, tid: str, raw: SandboxSpec) -> SandboxInfo:
        lim = resolve_resource_limits(raw.limits)
        spec = raw.model_copy(
            update={"limits": lim, "network": validate_network_policy(raw.network)}
        )
        info = await self._provider.create(tid, spec)
        try:
            await self._await_ready(info, tid)
        except Exception:
            await self._provider.delete(str(info.id))
            raise
        if info.expires_at is None:
            exp = info.created_at + timedelta(seconds=SANDBOX_HARD_TTL_SECONDS)
            info = info.model_copy(update={"expires_at": exp})
        dump = info.model_dump(include=_DB_COLS)
        await self._db("create", sandbox_id=str(info.id), task_id=tid, **dump)
        self._active[tid] = info
        return info

    async def get_or_create(
        self, task_id: str, *, spec: SandboxSpec | None = None
    ) -> SandboxInfo:
        """Return active sandbox for task_id, creating at most once concurrently."""
        async with self._locks.setdefault(task_id, asyncio.Lock()):
            if (c := self._active.get(task_id)) and c.status not in _INACTIVE:
                return c
            row = await self._db("get_by_task", task_id)
            if row is not None and row.status != "deleted":
                return await self._resume(row, task_id)
            if (warm := await self._db("claim_warm", task_id)) is not None:
                return await self._resume(warm, task_id, ready=True)
            return await self._provision(task_id, spec or self._spec)

    async def create(
        self, task_id: str, *, spec: SandboxSpec | None = None
    ) -> SandboxInfo:
        """Provision dedicated sandbox for task_id or raise if already active."""
        if await self.get(task_id) is not None:
            raise SandboxProviderError(f"Task {task_id} already has an active sandbox")
        return await self.get_or_create(task_id, spec=spec)

    async def get(self, task_id: str) -> SandboxInfo | None:
        """Return active sandbox metadata for task_id if present and not deleted."""
        if (cached := self._active.get(task_id)) is not None:
            return cached
        row = await self._db("get_by_task", task_id)
        if row is None or row.status == "deleted":
            return None
        return self._active.setdefault(task_id, _row_to_info(row))

    async def release(self, task_id: str, *, stop: bool = False) -> SandboxInfo | None:
        """Mark sandbox idle or stop container and persist updated status."""
        if (info := await self.get(task_id)) is None:
            return None
        target = SandboxStatus.stopped if stop else SandboxStatus.idle
        transition_status(info.status, target)
        info = info.model_copy(update={"status": target})
        if stop:
            info = await self._provider.stop(str(info.id))
        await self._db("set_status", str(info.id), target)
        self._active[task_id] = info
        return info

    async def destroy(self, task_id: str) -> bool:
        """Permanently delete task sandbox, close HTTP client, and mark deleted."""
        if (info := await self.get(task_id)) is None:
            return False
        if (cli := self._clients.pop(sid := str(info.id), None)) is not None:
            await cli.aclose()
        await self._provider.delete(sid)
        transition_status(info.status, SandboxStatus.deleted)
        await self._db("set_status", sid, SandboxStatus.deleted, touch_activity=True)
        self._active.pop(task_id, None)
        return True

    async def exec(self, task_id: str, request: ExecRequest) -> ExecResult:
        """Execute shell command lazily provisioning task_id sandbox."""
        info = await self.get_or_create(task_id)
        if info.status != SandboxStatus.busy:
            transition_status(info.status, SandboxStatus.busy)
        req = bound_exec_request(request, self._spec.limits)
        if info.provider == "fake" and not self._transport:
            return await self._provider.exec_raw(str(info.id), req)
        return await self.get_client(info, task_id=task_id).exec_shell(req)

    async def read_file(
        self, task_id: str, path: str, start_line: int = 1, end_line: int | None = None
    ) -> dict[str, Any]:
        """Delegate file read to task sandbox ToolServerClient."""
        cli = self.get_client(await self.get_or_create(task_id), task_id=task_id)
        return await cli.read_file(path, start_line=start_line, end_line=end_line)

    async def write_file(
        self, task_id: str, path: str, content: str, *, create_dirs: bool = True
    ) -> dict[str, Any]:
        """Delegate file write to task sandbox ToolServerClient."""
        cli = self.get_client(await self.get_or_create(task_id), task_id=task_id)
        return await cli.write_file(path, content, create_dirs=create_dirs)

    async def browser(
        self, task_id: str, action: str, payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Delegate browser action to task sandbox ToolServerClient."""
        if (act := action.strip().lower()) not in _BROWSER:
            raise SandboxProviderError(f"Unsupported browser action: {action!r}")
        cli = self.get_client(await self.get_or_create(task_id), task_id=task_id)
        b, m = (None, "GET") if act == "screenshot" else (payload or {}, "POST")
        kw: dict[str, Any] = {"idempotent": b is None, "json_body": b}
        return dict(await cli._request(m, f"/browser/{act}", **kw))


__all__ = ["SandboxLeaseStore", "SandboxManager"]
