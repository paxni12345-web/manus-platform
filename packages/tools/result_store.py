"""Persistent full tool result storage for replay timelines and UI inspection.

Callers: ToolExecutor, replay reconstruction helpers, and unit tests.
Constraints: Validates stored paths; supports object store, workspace, and memory.
"""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Final

from pydantic import BaseModel, Field

from packages.contracts.common import JsonDict, StepId, TaskId, UtcDateTime, utc_now
from packages.contracts.errors import ErrorCode
from packages.contracts.tool import ToolError, ToolResult
from packages.security.path_guard import resolve_in_workspace
from packages.tools.base import ArtifactStorePort, SandboxPort
from packages.tools.errors import ToolExecutionError

DEFAULT_RESULT_PREFIX: Final[str] = "tool-results"
_SAFE_KEY_RE: Final[re.Pattern[str]] = re.compile(r"[^A-Za-z0-9._/-]+")
_SAFE_SEG_RE: Final[re.Pattern[str]] = re.compile(r"[^A-Za-z0-9._-]+")


class StoredToolResult(BaseModel):
    """Canonical serialized full tool execution result stored for replay/UI."""

    result_ref: str = Field(min_length=1)
    task_id: str = Field(min_length=1)
    step_id: str = Field(min_length=1)
    tool_name: str = Field(min_length=1)
    ok: bool
    output: str | JsonDict = ""
    error: ToolError | None = None
    truncated: bool = False
    offload_path: str | None = None
    size_bytes: int = Field(default=0, ge=0)
    stored_at: UtcDateTime = Field(default_factory=utc_now)


class InMemoryArtifactStore:
    """In-memory ArtifactStorePort for unit tests and local execution."""

    def __init__(self) -> None:
        self._objects: dict[str, tuple[bytes, str]] = {}

    async def put_bytes(
        self, key: str, data: bytes, *, content_type: str = "application/octet-stream"
    ) -> str:
        """Persist raw bytes in memory and return normalized key."""
        norm = _normalize_storage_key(key)
        self._objects[norm] = (bytes(data), content_type)
        return norm

    async def get_bytes(self, key: str) -> bytes:
        """Return stored bytes or raise ToolExecutionError(NOT_FOUND_FILE)."""
        norm = _normalize_storage_key(key)
        entry = self._objects.get(norm)
        if entry is None:
            raise ToolExecutionError(
                ErrorCode.NOT_FOUND_FILE,
                f"Stored artifact not found: {norm!r}",
                retryable=False,
            )
        return entry[0]

    def keys(self) -> list[str]:
        """Return all stored keys in insertion order."""
        return list(self._objects.keys())


def _write_workspace_bytes_sync(root: Path, norm: str, data: bytes) -> None:
    target = resolve_in_workspace(norm, root)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = Path(f"{target}.tmp")
    tmp_path.write_bytes(data)
    tmp_path.replace(target)


def _read_workspace_bytes_sync(root: Path, norm: str) -> bytes:
    target = resolve_in_workspace(norm, root)
    if not target.is_file():
        raise ToolExecutionError(
            ErrorCode.NOT_FOUND_FILE,
            f"Workspace artifact not found: {norm!r}",
            retryable=False,
        )
    return target.read_bytes()


class WorkspaceArtifactStore:
    """Filesystem-confined ArtifactStorePort storing artifacts under workspace_root."""

    def __init__(self, workspace_root: Path | str) -> None:
        self._root = Path(workspace_root)

    async def put_bytes(
        self, key: str, data: bytes, *, content_type: str = "application/octet-stream"
    ) -> str:
        """Atomically write bytes into workspace_root under confined relative key."""
        _ = content_type
        norm = _normalize_storage_key(key)
        await asyncio.to_thread(_write_workspace_bytes_sync, self._root, norm, data)
        return norm

    async def get_bytes(self, key: str) -> bytes:
        """Read bytes from confined workspace_root or raise NOT_FOUND_FILE."""
        norm = _normalize_storage_key(key)
        return await asyncio.to_thread(_read_workspace_bytes_sync, self._root, norm)


def _normalize_storage_key(key: str) -> str:
    clean = _SAFE_KEY_RE.sub("-", key.strip()).lstrip("/")
    parts = [p for p in clean.split("/") if p and p not in {".", ".."}]
    if not parts:
        raise ValueError(f"Invalid storage key: {key!r}")
    return "/".join(parts)


def _safe_segment(raw: str, *, fallback: str) -> str:
    cleaned = _SAFE_SEG_RE.sub("-", raw.strip()).strip(".-")
    return (cleaned[:64] or fallback) if cleaned else fallback


class ToolResultStore:
    """Stores and retrieves un-truncated tool execution results for replay & UI."""

    def __init__(
        self,
        *,
        object_store: ArtifactStorePort | None = None,
        sandbox: SandboxPort | None = None,
        prefix: str = DEFAULT_RESULT_PREFIX,
    ) -> None:
        self._store: ArtifactStorePort = (
            object_store if object_store is not None else InMemoryArtifactStore()
        )
        self._sandbox = sandbox
        self._prefix = _normalize_storage_key(prefix)

    def build_key(
        self, task_id: TaskId | str, step_id: StepId | str, tool_name: str
    ) -> str:
        """Build deterministic storage key for a task/step/tool execution."""
        t = _safe_segment(str(task_id), fallback="task")
        s = _safe_segment(str(step_id), fallback="step")
        tool = _safe_segment(tool_name, fallback="tool")
        return f"{self._prefix}/{t}/{s}/{tool}.json"

    async def save(
        self,
        *,
        task_id: TaskId | str,
        step_id: StepId | str,
        tool_name: str,
        result: ToolResult,
        full_output: str | JsonDict | None = None,
        truncated: bool = False,
        offload_path: str | None = None,
    ) -> StoredToolResult:
        """Serialize and persist full ToolResult payload and return its record."""
        output_payload = result.output if full_output is None else full_output
        serialized = (
            output_payload
            if isinstance(output_payload, str)
            else json.dumps(output_payload, ensure_ascii=False, default=str)
        )
        key = self.build_key(task_id, step_id, tool_name)
        record = StoredToolResult(
            result_ref=key,
            task_id=str(task_id),
            step_id=str(step_id),
            tool_name=tool_name,
            ok=result.ok,
            output=output_payload,
            error=result.error,
            truncated=truncated,
            offload_path=offload_path,
            size_bytes=len(serialized.encode("utf-8")),
        )
        data = record.model_dump_json().encode("utf-8")
        stored_key = await self._store.put_bytes(
            key, data, content_type="application/json"
        )
        if stored_key != key:
            record = record.model_copy(update={"result_ref": stored_key})

        if self._sandbox is not None:
            safe_s = _safe_segment(str(step_id), fallback="step")
            safe_t = _safe_segment(tool_name, fallback="tool")
            await self._sandbox.write_file(
                f".agent/results/{safe_s}-{safe_t}.json",
                data.decode("utf-8"),
                create_dirs=True,
            )

        return record

    async def load(self, result_ref: str) -> StoredToolResult:
        """Load and deserialize a StoredToolResult by its storage key."""
        raw = await self._store.get_bytes(result_ref)
        return StoredToolResult.model_validate_json(raw.decode("utf-8"))

    async def load_for_step(
        self, task_id: TaskId | str, step_id: StepId | str, tool_name: str
    ) -> StoredToolResult:
        """Load StoredToolResult using deterministic task/step/tool coordinates."""
        return await self.load(self.build_key(task_id, step_id, tool_name))


__all__ = [
    "DEFAULT_RESULT_PREFIX",
    "InMemoryArtifactStore",
    "StoredToolResult",
    "ToolResultStore",
    "WorkspaceArtifactStore",
]
