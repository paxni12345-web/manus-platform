"""In-memory and TemporaryDirectory fake SandboxProvider for fast unit/CI tests.

Callers: Sandbox tests, agent loop mock runs, and local dry-run harness.
Constraints: Isolates workspaces in per-sandbox tempdirs; zero Docker required.
"""

from __future__ import annotations

import inspect
import tempfile
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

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
from packages.sandbox.toolserver.services.process_supervisor import ProcessSupervisor

ExecHandler = Callable[[str, ExecRequest, Path], ExecResult | Awaitable[ExecResult]]


@dataclass(slots=True)
class _FakeInstance:
    info: SandboxInfo
    spec: SandboxSpec
    temp_dir: tempfile.TemporaryDirectory[str]
    workdir: Path
    supervisor: ProcessSupervisor


class FakeProvider:
    """In-memory sandbox provider backed by isolated temporary directories."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        exec_handler: ExecHandler | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._exec_handler = exec_handler
        self._sandboxes: dict[str, _FakeInstance] = {}

    def _require(self, sandbox_id: str) -> _FakeInstance:
        inst = self._sandboxes.get(sandbox_id)
        if inst is None:
            raise SandboxProviderError(f"Fake sandbox not found: {sandbox_id}")
        return inst

    async def create(self, task_id: str, spec: SandboxSpec) -> SandboxInfo:
        """Create an isolated fake sandbox with an empty tempdir workspace."""
        _ = self._settings.sandbox
        sid = new_ulid()
        temp_dir = tempfile.TemporaryDirectory(prefix=f"manus_fake_{sid[:10]}_")
        workdir = Path(temp_dir.name)
        now = datetime.now(UTC)
        info = SandboxInfo(
            id=SandboxId(sid),
            task_id=TaskId(task_id),
            provider="fake",
            external_id=f"fake-{sid}",
            status=SandboxStatus.ready,
            endpoint=f"http://fake-sandbox.local/{sid}:8081",
            created_at=now,
            expires_at=now + timedelta(seconds=SANDBOX_HARD_TTL_SECONDS),
        )
        self._sandboxes[sid] = _FakeInstance(
            info=info,
            spec=spec,
            temp_dir=temp_dir,
            workdir=workdir,
            supervisor=ProcessSupervisor(workspace_root=workdir),
        )
        return info

    async def start(self, sandbox_id: str) -> SandboxInfo:
        """Transition a stopped fake sandbox back to ready."""
        inst = self._require(sandbox_id)
        inst.info = inst.info.model_copy(
            update={
                "status": SandboxStatus.ready,
                "endpoint": f"http://fake-sandbox.local/{sandbox_id}:8081",
            }
        )
        return inst.info

    async def stop(self, sandbox_id: str) -> SandboxInfo:
        """Stop a fake sandbox while preserving its temporary workspace."""
        inst = self._require(sandbox_id)
        await inst.supervisor.cleanup_all()
        inst.info = inst.info.model_copy(
            update={"status": SandboxStatus.stopped, "endpoint": None}
        )
        return inst.info

    async def delete(self, sandbox_id: str) -> None:
        """Delete a fake sandbox and clean up its temporary directory."""
        inst = self._sandboxes.pop(sandbox_id, None)
        if inst is None:
            raise SandboxProviderError(f"Fake sandbox not found: {sandbox_id}")
        await inst.supervisor.cleanup_all()
        inst.temp_dir.cleanup()

    async def exec_raw(self, sandbox_id: str, request: ExecRequest) -> ExecResult:
        """Execute request via optional custom handler or confined ProcessSupervisor."""
        inst = self._require(sandbox_id)
        if inst.info.status != SandboxStatus.ready:
            raise SandboxProviderError(
                f"Fake sandbox {sandbox_id} is {inst.info.status.value}, not ready"
            )
        if self._exec_handler is not None:
            out = self._exec_handler(sandbox_id, request, inst.workdir)
            return await out if inspect.isawaitable(out) else out
        try:
            return await inst.supervisor.run(request)
        except PermissionError as exc:
            raise SandboxProviderError(str(exc)) from exc

    async def get_endpoint(self, sandbox_id: str) -> str | None:
        """Return fake endpoint URL if sandbox is ready, else None."""
        return self._require(sandbox_id).info.endpoint

    async def list(self) -> list[SandboxInfo]:
        """List all tracked fake sandbox metadata."""
        return [inst.info for inst in self._sandboxes.values()]

    def get_workdir(self, sandbox_id: str) -> Path:
        """Test helper returning the isolated workspace Path for sandbox_id."""
        return self._require(sandbox_id).workdir

    def cleanup_all(self) -> None:
        """Test helper removing all remaining fake sandbox tempdirs."""
        for sid in list(self._sandboxes):
            inst = self._sandboxes.pop(sid)
            inst.temp_dir.cleanup()


__all__ = ["ExecHandler", "FakeProvider"]
