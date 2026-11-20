"""Workspace snapshot packaging, object-storage upload, and resume restoration.

Callers: SandboxManager/Reaper on idle stop/resume and snapshot unit tests.
Constraints: Reuses workspace_snapshot exclusions; enforces max_snapshot_bytes cap.
"""

from __future__ import annotations

import asyncio
import re
import tempfile
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.db.repositories.sandbox_repo import SandboxRepository
from packages.observability import get_logger
from packages.sandbox.manager import SandboxLeaseStore
from packages.sandbox.toolserver.services import workspace_snapshot as ws_snap
from packages.sandbox.toolserver.services.workspace_snapshot import SnapshotManifest

_logger = get_logger(__name__)
DEFAULT_MAX_SNAPSHOT_BYTES: Final[int] = 512 * 1024 * 1024
_SAFE_KEY_RE: Final[re.Pattern[str]] = re.compile(r"[^A-Za-z0-9._/-]+")
_UowFactory = Callable[[], AbstractAsyncContextManager[Any]]


def _norm(key: str) -> str:
    clean = _SAFE_KEY_RE.sub("-", key.strip()).lstrip("/")
    parts = [p for p in clean.split("/") if p and p not in {".", ".."}]
    if not parts:
        raise AppError(ErrorCode.VALIDATION_ERROR, f"Invalid snapshot key: {key!r}")
    return "/".join(parts)


@runtime_checkable
class SnapshotStorePort(Protocol):
    """Async byte storage port backing compressed sandbox workspace snapshots."""

    async def put_bytes(self, key: str, data: bytes, **kw: Any) -> str: ...
    async def get_bytes(self, key: str) -> bytes: ...
    async def delete(self, key: str) -> bool: ...
    async def exists(self, key: str) -> bool: ...


class InMemorySnapshotStore:
    """In-memory SnapshotStorePort for unit tests and local FakeProvider runs."""

    def __init__(self) -> None:
        self._objects: dict[str, bytes] = {}

    async def put_bytes(self, key: str, data: bytes, **_: Any) -> str:
        norm = _norm(key)
        self._objects[norm] = bytes(data)
        return norm

    async def get_bytes(self, key: str) -> bytes:
        if (payload := self._objects.get(norm := _norm(key))) is None:
            raise AppError(ErrorCode.NOT_FOUND_FILE, f"Snapshot not found: {norm!r}")
        return payload

    async def delete(self, key: str) -> bool:
        return self._objects.pop(_norm(key), None) is not None

    async def exists(self, key: str) -> bool:
        return _norm(key) in self._objects


def _write_atomic(dest: Path, data: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.tmp")
    tmp.write_bytes(data)
    tmp.replace(dest)


class LocalSnapshotStore:
    """Filesystem SnapshotStorePort storing compressed archives under root_dir."""

    def __init__(self, root_dir: Path | str) -> None:
        self._root = Path(root_dir).resolve(strict=False)

    def _resolve(self, key: str) -> Path:
        dest = (self._root / _norm(key)).resolve(strict=False)
        if dest != self._root and self._root not in dest.parents:
            raise AppError(ErrorCode.PATH_TRAVERSAL, f"Key escapes root: {key!r}")
        return dest

    async def put_bytes(self, key: str, data: bytes, **_: Any) -> str:
        norm = _norm(key)
        await asyncio.to_thread(_write_atomic, self._resolve(norm), data)
        return norm

    async def get_bytes(self, key: str) -> bytes:
        dest = self._resolve(key)
        if not await asyncio.to_thread(dest.is_file):
            raise AppError(ErrorCode.NOT_FOUND_FILE, f"Snapshot not found: {key!r}")
        return await asyncio.to_thread(dest.read_bytes)

    async def delete(self, key: str) -> bool:
        dest = self._resolve(key)
        if not await asyncio.to_thread(dest.is_file):
            return False
        await asyncio.to_thread(dest.unlink)
        return True

    async def exists(self, key: str) -> bool:
        return await asyncio.to_thread(self._resolve(key).is_file)


class WorkspaceSnapshotResult(BaseModel):
    """Metadata returned after packaging and storing a sandbox workspace snapshot."""

    model_config = ConfigDict(frozen=True)
    sandbox_id: str
    task_id: str | None = None
    snapshot_key: str
    compression: str
    file_count: int = Field(ge=0)
    bytes_total: int = Field(ge=0)
    archive_bytes: int = Field(ge=0)


def _pack_dir(src: Path, excludes: tuple[str, ...]) -> tuple[SnapshotManifest, bytes]:
    with tempfile.TemporaryDirectory(prefix="manus_snap_") as tmp:
        out = Path(tmp) / "workspace.tar.zst"
        mf = ws_snap.create_workspace_snapshot(src, out, extra_excludes=excludes)
        return mf, out.read_bytes()


def _unpack_bytes(
    payload: bytes, suffix: str, dest: Path, cap: int
) -> SnapshotManifest:
    with tempfile.TemporaryDirectory(prefix="manus_restore_") as tmp:
        arc = Path(tmp) / f"snapshot{suffix}"
        arc.write_bytes(payload)
        try:
            return ws_snap.restore_workspace_snapshot(arc, dest, max_restore_bytes=cap)
        except ws_snap.SnapshotError as exc:
            raise AppError(ErrorCode.VALIDATION_ERROR, str(exc)) from exc


class WorkspaceSnapshotManager:
    """Packages confined sandbox workspaces to object storage and restores on resume."""

    def __init__(
        self,
        *,
        store: SnapshotStorePort | None = None,
        lease_store: SandboxLeaseStore | None = None,
        uow_factory: _UowFactory | None = None,
        max_snapshot_bytes: int = DEFAULT_MAX_SNAPSHOT_BYTES,
        prefix: str = "sandbox-snapshots",
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._store: SnapshotStorePort = store or InMemorySnapshotStore()
        self._lease_store, self._uow_factory = lease_store, uow_factory
        self._max_bytes = max(1, int(max_snapshot_bytes))
        self._prefix, self._clock, self._db_lock = _norm(prefix), clock, asyncio.Lock()

    async def _attach_db(self, sandbox_id: str, key: str) -> None:
        if self._uow_factory is not None:
            async with AsyncExitStack() as stack:
                uow = await stack.enter_async_context(self._uow_factory())
                await uow.sandboxes.attach_snapshot(sandbox_id, key)
        elif isinstance(self._lease_store, SandboxRepository) or hasattr(
            self._lease_store, "attach_snapshot"
        ):
            async with self._db_lock:
                await self._lease_store.attach_snapshot(sandbox_id, key)  # type: ignore[union-attr]

    def build_key(
        self, sandbox_id: str, *, task_id: str | None = None, compression: str = "zstd"
    ) -> str:
        """Build a canonical timestamped object-storage snapshot key."""
        ts = self._clock().astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
        ext = ".tar.zst" if compression == "zstd" else ".tar.gz"
        return _norm(f"{self._prefix}/{task_id or 'pool'}/{sandbox_id}/{ts}{ext}")

    async def snapshot_directory(
        self,
        sandbox_id: str,
        workspace_dir: Path | str,
        *,
        task_id: str | None = None,
        extra_excludes: tuple[str, ...] = (),
        attach_db: bool = True,
    ) -> WorkspaceSnapshotResult:
        """Archive workspace_dir, enforce size cap, upload, and attach DB key."""
        mf, payload = await asyncio.to_thread(
            _pack_dir, Path(workspace_dir), extra_excludes
        )
        if mf.bytes_total > self._max_bytes or len(payload) > self._max_bytes:
            msg = f"Workspace snapshot exceeds max size of {self._max_bytes} bytes."
            raise AppError(ErrorCode.VALIDATION_ERROR, msg)
        key = self.build_key(sandbox_id, task_id=task_id, compression=mf.compression)
        stored = await self._store.put_bytes(key, payload)
        if attach_db:
            await self._attach_db(sandbox_id, stored)
        _logger.info("sandbox_snapshot.created", sandbox_id=sandbox_id)
        return WorkspaceSnapshotResult(
            sandbox_id=sandbox_id,
            task_id=task_id,
            snapshot_key=stored,
            compression=mf.compression,
            file_count=mf.file_count,
            bytes_total=mf.bytes_total,
            archive_bytes=len(payload),
        )

    async def restore_directory(
        self,
        snapshot_key: str,
        target_dir: Path | str,
        *,
        max_restore_bytes: int | None = None,
    ) -> SnapshotManifest:
        """Download snapshot_key from store and extract safely into target_dir."""
        cap = max_restore_bytes if max_restore_bytes is not None else self._max_bytes
        payload = await self._store.get_bytes(snapshot_key)
        if len(payload) > cap:
            msg = f"Snapshot archive exceeds max restore size of {cap} bytes."
            raise AppError(ErrorCode.VALIDATION_ERROR, msg)
        suffix = ".tar.zst" if payload[:4] == b"\x28\xb5\x2f\xfd" else ".tar.gz"
        return await asyncio.to_thread(
            _unpack_bytes, payload, suffix, Path(target_dir), cap
        )
