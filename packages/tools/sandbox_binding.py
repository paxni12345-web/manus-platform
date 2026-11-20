"""Adapter translating ToolContext sandbox operations to SandboxManager/Client.

Callers: Concrete sandbox tools, output offloading helpers, and worker runtime.
Constraints: Hides provider details behind SandboxPort; maps to ToolExecutionError.
"""

from __future__ import annotations

from collections.abc import Awaitable
from pathlib import Path
from typing import TYPE_CHECKING, Any, NoReturn

from packages.contracts.common import JsonDict, TaskId
from packages.contracts.errors import ErrorCode
from packages.contracts.sandbox import ExecRequest, SandboxInfo, SandboxSpec
from packages.tools import errors as err
from packages.tools.base import SandboxPort, ToolContext

if TYPE_CHECKING:
    from packages.sandbox.client import ToolServerClient
    from packages.sandbox.manager import SandboxManager


_STATUS_ERROR_CODES = {404: ErrorCode.NOT_FOUND_FILE, 409: ErrorCode.INVALID_TRANSITION}


def is_not_found_error(exc: err.ToolExecutionError) -> bool:
    """Return True if exc indicates a missing sandbox file or session (HTTP 404)."""
    return exc.code == ErrorCode.NOT_FOUND_FILE


def _translate_error(
    exc: Exception, *, sandbox_id: str | None = None, op: str = "sandbox"
) -> NoReturn:
    if isinstance(exc, err.ToolExecutionError):
        raise exc
    status = getattr(exc, "status_code", None)
    if isinstance(exc, TimeoutError) or status in {408, 504}:
        raise err.ToolTimeout(f"{op} timed out: {exc}", tool_name=op) from exc
    if status == 403:
        raise err.PolicyDenied(f"{op} denied by policy: {exc}") from exc
    if status in {400, 422}:
        raise err.ToolArgumentError(f"{op} rejected: {exc}") from exc
    if isinstance(status, int) and status in _STATUS_ERROR_CODES:
        code = _STATUS_ERROR_CODES[status]
        raise err.ToolExecutionError(
            code, f"{op}: {exc}", retryable=False, details={"status_code": status}
        ) from exc
    dt = {"status_code": status} if isinstance(status, int) else None
    raise err.SandboxUnavailable(
        f"{op} failed: {exc}", sandbox_id=sandbox_id, details=dt
    ) from exc


class SandboxBinding:
    """Provider-agnostic SandboxPort backed by SandboxManager or ToolServerClient."""

    def __init__(
        self,
        *,
        task_id: TaskId | str,
        manager: SandboxManager | None = None,
        client: ToolServerClient | None = None,
        workspace_dir: Path | str | None = None,
        spec: SandboxSpec | None = None,
        sandbox_id: str | None = None,
    ) -> None:
        self.task_id, self.sandbox_id = str(task_id), sandbox_id
        self._manager, self._client, self._spec = manager, client, spec
        self.workspace_dir: Path | None = Path(workspace_dir) if workspace_dir else None

    @classmethod
    def from_manager(
        cls, manager: SandboxManager, task_id: TaskId | str, **kwargs: Any
    ) -> SandboxBinding:
        """Construct a SandboxBinding delegating lifecycle and RPC to manager."""
        return cls(task_id=task_id, manager=manager, **kwargs)

    @classmethod
    def from_client(
        cls, client: ToolServerClient, task_id: TaskId | str, **kwargs: Any
    ) -> SandboxBinding:
        """Construct a SandboxBinding directly over an existing ToolServerClient."""
        return cls(task_id=task_id, client=client, **kwargs)

    @classmethod
    def from_context(cls, ctx: ToolContext) -> SandboxPort:
        """Return ctx.sandbox or raise SandboxUnavailable if unbound."""
        if ctx.sandbox is not None:
            return ctx.sandbox
        sid = str(ctx.sandbox_id) if ctx.sandbox_id is not None else None
        hint = "Attach SandboxBinding to ToolContext before running tools."
        raise err.SandboxUnavailable("Sandbox unbound", sandbox_id=sid, hint=hint)

    async def _run[T](self, op: str, coro: Awaitable[T]) -> T:
        try:
            return await coro
        except Exception as exc:
            _translate_error(exc, sandbox_id=self.sandbox_id, op=op)

    async def _rpc(self, op: str, coro: Awaitable[Any]) -> JsonDict:
        raw = await self._run(op, coro)
        if isinstance(raw, dict):
            return dict(raw)
        if isinstance(raw, list):
            return {"items": list(raw)}
        if hasattr(raw, "model_dump"):
            return dict(raw.model_dump())
        raise err.SandboxUnavailable(f"Unexpected {op} result: {type(raw).__name__}")

    async def ensure_ready(self) -> SandboxInfo | None:
        """Lazily provision or resume the task sandbox via SandboxManager."""
        if self._manager is None and self._client is not None:
            return None
        if self._manager is None:
            raise err.SandboxUnavailable("Sandbox unbound", sandbox_id=self.sandbox_id)
        coro = self._manager.get_or_create(self.task_id, spec=self._spec)
        info = await self._run("sandbox.ensure_ready", coro)
        self.sandbox_id = str(info.id)
        return info

    async def get_client(self) -> ToolServerClient:
        """Return an authenticated ToolServerClient for this task's sandbox."""
        if self._client is not None:
            return self._client
        info = await self.ensure_ready()
        if self._manager is None or info is None:
            raise err.SandboxUnavailable("Unable to resolve ToolServerClient")
        try:
            return self._manager.get_client(info, task_id=self.task_id)
        except Exception as exc:
            _translate_error(exc, sandbox_id=self.sandbox_id, op="sandbox.get_client")

    async def exec_shell(
        self,
        command: str,
        *,
        cwd: str = "/workspace",
        timeout_s: int = 60,
        env: dict[str, str] | None = None,
        background: bool = False,
        session_id: str | None = None,
    ) -> JsonDict:
        """Execute a foreground or background shell command inside the sandbox."""
        req = ExecRequest(
            command=command,
            cwd=cwd,
            timeout_s=timeout_s,
            env=dict(env or {}),
            background=background,
            session_id=session_id,
        )
        if (m := self._manager) is not None:
            return await self._rpc("sandbox.exec_shell", m.exec(self.task_id, req))
        c = await self.get_client()
        return await self._rpc("sandbox.exec_shell", c.exec_shell(req))

    async def read_file(
        self, path: str, *, start_line: int = 1, end_line: int | None = None
    ) -> JsonDict:
        """Read bounded lines from a file inside the sandbox workspace."""
        s, e = start_line, end_line
        if (m := self._manager) is not None:
            return await self._rpc(
                "sandbox.read_file",
                m.read_file(self.task_id, path, start_line=s, end_line=e),
            )
        c = await self.get_client()
        return await self._rpc(
            "sandbox.read_file", c.read_file(path, start_line=s, end_line=e)
        )

    async def write_file(
        self, path: str, content: str, *, create_dirs: bool = True
    ) -> JsonDict:
        """Write text atomically to a file inside the sandbox workspace."""
        cd = create_dirs
        if (m := self._manager) is not None:
            return await self._rpc(
                "sandbox.write_file",
                m.write_file(self.task_id, path, content, create_dirs=cd),
            )
        c = await self.get_client()
        return await self._rpc(
            "sandbox.write_file", c.write_file(path, content, create_dirs=cd)
        )

    async def python_exec(
        self, code: str, *, cwd: str = "/workspace", timeout_s: int = 60
    ) -> JsonDict:
        """Execute Python code in an isolated sandbox subprocess."""
        c = await self.get_client()
        return await self._rpc(
            "sandbox.python_exec", c.python_exec(code, cwd=cwd, timeout_s=timeout_s)
        )

    async def browser(
        self, action: str, payload: dict[str, Any] | None = None
    ) -> JsonDict:
        """Run a browser automation action inside the sandbox."""
        if (m := self._manager) is not None:
            return await self._rpc(
                "sandbox.browser", m.browser(self.task_id, action, payload=payload)
            )
        c, act = await self.get_client(), action.strip().lower()
        coro = (
            c._request("GET", "/browser/screenshot", idempotent=True)
            if act == "screenshot"
            else c._request("POST", f"/browser/{act}", json_body=payload or {})
        )
        return await self._rpc("sandbox.browser", coro)

    async def write_stdin(self, session_id: str, data: str) -> JsonDict:
        """Send input data to an active PTY shell session."""
        c = await self.get_client()
        return await self._rpc("sandbox.write_stdin", c.write_stdin(session_id, data))

    async def kill_session(self, session_id: str) -> JsonDict:
        """Terminate an active shell session."""
        c = await self.get_client()
        return await self._rpc("sandbox.kill_session", c.kill_session(session_id))

    async def list_ports(self) -> list[JsonDict]:
        """List active listening ports exposed by processes inside the sandbox."""
        c = await self.get_client()
        return [dict(p) for p in await self._run("sandbox.list_ports", c.list_ports())]

    async def health(self) -> JsonDict:
        """Query ToolServer readiness inside the bound sandbox."""
        c = await self.get_client()
        return await self._rpc("sandbox.health", c.health())

    async def request(self, method: str, path: str, **kwargs: Any) -> JsonDict:
        """Perform a provider-agnostic ToolServer HTTP RPC request."""
        c = await self.get_client()
        return await self._rpc("sandbox.request", c._request(method, path, **kwargs))


__all__ = ["SandboxBinding", "is_not_found_error"]
