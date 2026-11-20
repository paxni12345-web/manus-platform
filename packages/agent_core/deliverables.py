"""Workspace deliverable collection, deduplication, classification, and signing.

Callers: finish_validator, verifier, runtime finalization, and unit tests.
Constraints: Validates paths with path_guard; deduplicates repeated file paths.
"""

from __future__ import annotations

import hashlib
import mimetypes
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import Any, Final, Protocol, runtime_checkable

import packages.contracts.common as _cm
import packages.contracts.files as _cf
from packages.agent_core.state import AgentRuntimeState
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.tool import DeliverableSpec
from packages.security.path_guard import resolve_in_workspace
from packages.security.signed_urls import sign_url
from packages.tools.base import SandboxPort

type _Entry = DeliverableSpec | _cf.FileRef | str
type _Dedup = tuple[str, str, _cf.FileRef | None]


class DeliverableKind(StrEnum):
    """High-level artifact category used for classification and verification."""

    document = "document"
    spreadsheet = "spreadsheet"
    presentation = "presentation"
    image = "image"
    code = "code"
    web = "web"
    data = "data"
    archive = "archive"
    other = "other"


_EXT_KINDS: Final[dict[str, DeliverableKind]] = {
    e: DeliverableKind(k)
    for row in (
        "document|.md,.txt,.pdf,.docx spreadsheet|.csv,.tsv,.xlsx "
        "presentation|.pptx image|.png,.jpg,.jpeg,.svg "
        "code|.py,.ts,.js web|.html,.css data|.json,.yaml,.yml archive|.zip"
    ).split()
    for k, ex in [row.split("|")]
    for e in ex.split(",")
}


@runtime_checkable
class FileRepoPort(Protocol):
    """Structural repository port matching FileRepository deliverable methods."""

    async def upsert_by_path(self, **kwargs: Any) -> Any: ...
    async def mark_deliverable(self, f: str, *, is_deliverable: bool = True) -> Any: ...
    async def get_latest_by_path(self, task_id: str, path: str) -> Any | None: ...


@dataclass(frozen=True, slots=True)
class CollectedDeliverable:
    """Validated bundle pairing FileRef with DeliverableKind and optional SignedUrl."""

    path: str
    description: str
    kind: DeliverableKind
    file_ref: _cf.FileRef
    signed_url: _cf.SignedUrl | None = None


@dataclass(frozen=True, slots=True)
class CollectionOutcome:
    """Deduplicated deliverable collection result with missing/rejected paths."""

    items: tuple[CollectedDeliverable, ...]
    missing_paths: tuple[str, ...]
    rejected_paths: tuple[tuple[str, str], ...]


def normalize_deliverable_path(raw: str, *, workspace_root: Path | None = None) -> str:
    """Validate workspace-relative path safely, blocking traversal and escapes."""
    try:
        rel = _cf.validate_workspace_relative_path(raw.strip().removeprefix("./"))
    except ValueError as exc:
        raise AppError(ErrorCode.PATH_TRAVERSAL, str(exc)) from exc
    if workspace_root is not None:
        resolve_in_workspace(rel, workspace_root)
    return rel


def classify_deliverable(
    path: str, *, mime: str | None = None
) -> tuple[DeliverableKind, str]:
    """Infer DeliverableKind and MIME type from extension and optional hint."""
    ext = PurePosixPath(path).suffix.lower()
    kind = _EXT_KINDS.get(ext, DeliverableKind.other)
    guessed = "text/typescript" if ext == ".ts" else mimetypes.guess_type(path)[0]
    return kind, mime or guessed or "application/octet-stream"


def deduplicate_deliverable_refs(
    sources: Iterable[_Entry],
    *,
    workspace_root: Path | None = None,
    rejected: list[tuple[str, str]] | None = None,
) -> list[_Dedup]:
    """Collapse duplicate paths while preserving order and richest metadata."""
    ordered: dict[str, _Dedup] = {}
    for entry in sources:
        raw = entry if isinstance(entry, str) else entry.path
        desc = entry.description if isinstance(entry, DeliverableSpec) else ""
        ref = entry if isinstance(entry, _cf.FileRef) else None
        try:
            rel = normalize_deliverable_path(raw, workspace_root=workspace_root)
        except AppError as exc:
            if rejected is None:
                raise
            rejected.append((raw, exc.message))
            continue
        prev = ordered.get(rel)
        dv, rv = (prev[1] if prev else "") or desc, ref or (prev[2] if prev else None)
        ordered[rel] = (rel, dv, rv)
    return list(ordered.values())


class DeliverablesCollector:
    """Collects, deduplicates, marks is_deliverable, and mints signed URLs."""

    def __init__(
        self,
        *,
        file_repo: FileRepoPort | None = None,
        workspace_root: Path | None = None,
        sandbox: SandboxPort | None = None,
    ) -> None:
        self._repo, self._workspace, self._sandbox = file_repo, workspace_root, sandbox

    async def _inspect(self, rel: str) -> tuple[bool, int, str | None]:
        if self._workspace is not None:
            if (target := resolve_in_workspace(rel, self._workspace)).is_file():
                data = target.read_bytes()
                return True, len(data), hashlib.sha256(data).hexdigest()
        if self._sandbox is None:
            return False, 0, None
        try:
            resp = await self._sandbox.read_file(rel, start_line=1, end_line=1)
            raw = str(resp.get("content", "")).encode("utf-8")
            sz = int(resp.get("size", len(raw)))
            return True, sz, hashlib.sha256(raw).hexdigest()
        except Exception:
            return False, 0, None

    async def _sync_repo(self, tid: str, fref: _cf.FileRef) -> _cm.FileId:
        if self._repo is None:
            return fref.id
        if (ex := await self._repo.get_latest_by_path(tid, fref.path)) is not None:
            mk = await self._repo.mark_deliverable(str(ex.id), is_deliverable=True)
            return _cm.FileId(str(mk.id))
        d = fref.model_dump(include={"path", "mime", "size", "storage_key", "sha256"})
        d.update(task_id=tid, is_deliverable=True, file_id=str(fref.id))
        row = await self._repo.upsert_by_path(**d)
        return _cm.FileId(str(row.id))

    async def collect(
        self,
        task_id: _cm.TaskId | str,
        entries: Sequence[_Entry],
        *,
        require_exists: bool = True,
        signing_secret: str | None = None,
        base_url: str = "http://localhost:8000",
        user_id: str | None = None,
        ttl_seconds: int = 900,
    ) -> CollectionOutcome:
        """Deduplicate, verify existence, mark deliverables, and build FileRefs."""
        tid = _cm.TaskId(str(task_id))
        rejected: list[tuple[str, str]] = []
        dedupe_fn = deduplicate_deliverable_refs
        unique = dedupe_fn(entries, workspace_root=self._workspace, rejected=rejected)
        items: list[CollectedDeliverable] = []
        missing: list[str] = []
        for rel, desc, hint in unique:
            kind, mime = classify_deliverable(rel, mime=hint.mime if hint else None)
            exists, sz, sha = await self._inspect(rel)
            if not exists and require_exists:
                missing.append(rel)
                continue
            if not exists and hint is not None:
                sz, sha = hint.size, hint.sha256
            fref = _cf.FileRef(
                id=hint.id if hint else _cm.new_file_id(),
                task_id=tid,
                path=rel,
                mime=mime,
                size=sz,
                storage_key=hint.storage_key if hint else f"tasks/{tid}/files/{rel}",
                is_deliverable=True,
                sha256=sha,
            )
            sid = await self._sync_repo(str(tid), fref)
            fref = fref if sid == fref.id else fref.model_copy(update={"id": sid})
            signed = None
            if signing_secret:
                signed = self.build_signed_url(
                    fref,
                    base_url=base_url,
                    secret=signing_secret,
                    user_id=user_id,
                    ttl_seconds=ttl_seconds,
                )
            items.append(CollectedDeliverable(rel, desc, kind, fref, signed))
        return CollectionOutcome(tuple(items), tuple(missing), tuple(rejected))

    @staticmethod
    def build_signed_url(
        file_ref: _cf.FileRef,
        *,
        base_url: str,
        secret: str,
        user_id: str | None = None,
        ttl_seconds: int = 900,
        now: int | None = None,
    ) -> _cf.SignedUrl:
        """Mint an HMAC-signed SignedUrl for a deliverable FileRef."""
        ts = now if now is not None else int(_cm.utc_now().timestamp())
        qs = f"?uid={user_id}" if user_id else ""
        url = f"{base_url.rstrip('/')}/v1/files/{file_ref.id}{qs}"
        signed = sign_url(url, secret=secret, ttl_seconds=ttl_seconds, now=ts)
        exp = _cm.utc_now().fromtimestamp(ts + ttl_seconds, tz=_cm.utc_now().tzinfo)
        return _cf.SignedUrl(url=signed, expires_at=exp)

    async def collect_from_state(
        self, state: AgentRuntimeState, **kw: Any
    ) -> CollectionOutcome:
        """Collect deduplicated deliverables recorded in AgentRuntimeState."""
        entries: list[_Entry] = [*state.deliverables, *state.artifacts]
        return await self.collect(state.task_id, entries, **kw)


__all__ = (
    "CollectedDeliverable CollectionOutcome DeliverableKind DeliverablesCollector "
    "FileRepoPort classify_deliverable deduplicate_deliverable_refs "
    "normalize_deliverable_path"
).split()
