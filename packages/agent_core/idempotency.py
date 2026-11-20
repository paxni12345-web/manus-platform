"""Deterministic step_id and idempotency_key generation plus replay deduplication.

Callers: step_runner, runtime resume flow, and unit tests.
Constraints: Resumed steps never replay side effects; zero apps.* imports.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Awaitable, Callable, Mapping
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Protocol, TypeVar, runtime_checkable

from pydantic import BaseModel
from ulid import ULID

from packages.contracts.common import StepId, TaskId
from packages.contracts.step import StepStatus

T = TypeVar("T")
_Tid = TaskId | str
_Args = Mapping[str, Any] | None
FINAL_DEDUPE_STATUSES = frozenset({StepStatus.completed, StepStatus.skipped})
_FINISH_FIELDS: set[str] = set(
    "status result_ref duration_ms tokens_in tokens_out cost_usd".split()
)


def _json_default(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, set | frozenset):
        return sorted(value, key=str)
    return str(value)


def canonical_step_payload(
    task_id: _Tid, seq: int, tool: str, args: _Args = None
) -> bytes:
    """Serialize canonical step identity tuple into deterministic UTF-8 JSON bytes."""
    body = {"task_id": str(task_id), "seq": seq, "tool": tool, "args": dict(args or {})}
    s = json.dumps(
        body,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        default=_json_default,
    )
    return s.encode("utf-8")


def compute_idempotency_key(
    task_id: _Tid, seq: int, tool: str, args: _Args = None
) -> str:
    """Return deterministic SHA-256 idempotency key (69 chars, fits String(128))."""
    digest = hashlib.sha256(
        canonical_step_payload(task_id, seq, tool, args)
    ).hexdigest()
    return f"step:{digest}"


def compute_step_id(task_id: _Tid, seq: int, tool: str, args: _Args = None) -> StepId:
    """Return deterministic 26-char Crockford Base32 ULID StepId for step identity."""
    digest = hashlib.sha256(canonical_step_payload(task_id, seq, tool, args)).digest()
    return StepId(str(ULID.from_bytes(digest[:16])))


class CachedStepOutcome(BaseModel):
    """Deduplicated outcome for an executed or replayed idempotent tool step."""

    step_id: StepId
    idempotency_key: str
    seq: int
    tool: str
    status: StepStatus = StepStatus.completed
    result_ref: str | None = None
    result: Any = None
    duration_ms: int | None = None
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: Decimal = Decimal("0")
    replayed: bool = False


@runtime_checkable
class StepRepoPort(Protocol):
    """Structural repository port matching StepRepository methods."""

    async def get_by_idempotency_key(self, task_id: str, key: str) -> Any | None: ...
    async def list_by_task(self, task_id: str) -> list[Any]: ...
    async def create(self, **kwargs: Any) -> Any: ...
    async def finish(self, step_id: str, **kwargs: Any) -> Any: ...


def _build_outcome(
    step_id: StepId,
    key: str,
    seq: int,
    tool: str,
    meta: Mapping[str, Any],
    *,
    result: Any = None,
    replayed: bool = False,
) -> CachedStepOutcome:
    d: dict[str, Any] = {"step_id": step_id, "idempotency_key": key, "seq": seq}
    d.update({"tool": tool, "result": result, "replayed": replayed})
    for k in _FINISH_FIELDS:
        if (v := meta.get(k)) is not None:
            d[k] = Decimal(str(v)) if k == "cost_usd" else v
    return CachedStepOutcome.model_validate(d)


def _row_to_outcome(row: Any, *, key: str | None = None) -> CachedStepOutcome:
    ik = str(getattr(row, "idempotency_key", None) or key or "")
    meta = {k: getattr(row, k, None) for k in _FINISH_FIELDS}
    return _build_outcome(
        StepId(str(row.id)), ik, int(row.seq), str(row.tool), meta, replayed=True
    )


class StepIdempotencyStore:
    """In-memory and DB-backed step deduplication store for resume safety."""

    def __init__(
        self, *, dedupe_statuses: frozenset[StepStatus] = FINAL_DEDUPE_STATUSES
    ) -> None:
        self._dedupe_statuses = dedupe_statuses
        self._cache: dict[tuple[str, str], CachedStepOutcome] = {}

    def key_for(self, task_id: _Tid, seq: int, tool: str, args: _Args = None) -> str:
        """Compute canonical idempotency key for the given step attributes."""
        return compute_idempotency_key(task_id, seq, tool, args)

    def step_id_for(
        self, task_id: _Tid, seq: int, tool: str, args: _Args = None
    ) -> StepId:
        """Compute deterministic ULID StepId for the given step attributes."""
        return compute_step_id(task_id, seq, tool, args)

    def record(self, task_id: _Tid, outcome: CachedStepOutcome) -> None:
        """Record a step outcome in memory under its (task_id, idempotency_key)."""
        self._cache[(str(task_id), outcome.idempotency_key)] = outcome

    async def warm_from_repo(self, task_id: _Tid, step_repo: StepRepoPort) -> int:
        """Preload completed/skipped persisted steps into cache; return count."""
        loaded, tid = 0, str(task_id)
        for row in await step_repo.list_by_task(tid):
            if not (key := getattr(row, "idempotency_key", None)):
                continue
            outcome = _row_to_outcome(row, key=str(key))
            if outcome.status in self._dedupe_statuses:
                self._cache[(tid, outcome.idempotency_key)] = outcome
                loaded += 1
        return loaded

    async def _lookup(
        self, tid: str, key: str, step_repo: StepRepoPort | None
    ) -> tuple[CachedStepOutcome | None, Any | None]:
        cached = self._cache.get((tid, key))
        if cached is not None and cached.status in self._dedupe_statuses:
            return cached.model_copy(update={"replayed": True}), None
        if step_repo is None:
            return None, None
        row = await step_repo.get_by_idempotency_key(tid, key)
        if row is not None:
            outcome = _row_to_outcome(row, key=key)
            if outcome.status in self._dedupe_statuses:
                self._cache[(tid, key)] = outcome
                return outcome, row
        return None, row

    async def check_step(
        self,
        task_id: _Tid,
        seq: int,
        tool: str,
        args: _Args = None,
        *,
        step_repo: StepRepoPort | None = None,
    ) -> CachedStepOutcome | None:
        """Return prior completed/skipped step outcome if present, else None."""
        tid, key = str(task_id), compute_idempotency_key(task_id, seq, tool, args)
        found, _ = await self._lookup(tid, key, step_repo)
        return found

    async def execute_idempotent(
        self,
        *,
        task_id: _Tid,
        seq: int,
        tool: str,
        args: _Args = None,
        executor: Callable[[StepId], Awaitable[T]],
        step_repo: StepRepoPort | None = None,
        parent_step_id: StepId | str | None = None,
        extract_metrics: Callable[[T], Mapping[str, Any]] | None = None,
    ) -> CachedStepOutcome:
        """Execute step once or return deduplicated CachedStepOutcome on replay."""
        tid, key = str(task_id), compute_idempotency_key(task_id, seq, tool, args)
        found, existing = await self._lookup(tid, key, step_repo)
        if found is not None:
            return found
        step_id = compute_step_id(tid, seq, tool, args)
        if step_repo is not None:
            if existing is not None:
                step_id = StepId(str(existing.id))
            else:
                p_id = str(parent_step_id) if parent_step_id else None
                kw: dict[str, Any] = {"task_id": tid, "seq": seq, "tool": tool}
                kw.update({"args": dict(args or {}), "parent_step_id": p_id})
                kw.update({"idempotency_key": key, "status": StepStatus.running})
                await step_repo.create(step_id=str(step_id), **kw)
        try:
            raw = await executor(step_id)
        except Exception:
            if step_repo is not None:
                await step_repo.finish(str(step_id), status=StepStatus.failed)
            raise
        meta = (
            dict(extract_metrics(raw))
            if extract_metrics is not None
            else (dict(raw) if isinstance(raw, Mapping) else {})
        )
        outcome = _build_outcome(step_id, key, seq, tool, meta, result=raw)
        if step_repo is not None:
            await step_repo.finish(
                str(step_id), **outcome.model_dump(include=_FINISH_FIELDS)
            )
        self._cache[(tid, key)] = outcome
        return outcome


__all__ = [
    "FINAL_DEDUPE_STATUSES",
    "CachedStepOutcome",
    "StepIdempotencyStore",
    "StepRepoPort",
    "canonical_step_payload",
    "compute_idempotency_key",
    "compute_step_id",
]
