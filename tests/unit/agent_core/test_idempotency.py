"""Unit tests for packages/agent_core/idempotency.py.

Covers: Deterministic key/StepId computation, deduplication of completed/skipped
steps across restarts without replaying side effects, and failed step retries.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Any

import pytest
from pydantic import BaseModel

from packages.agent_core.idempotency import (
    CachedStepOutcome,
    StepIdempotencyStore,
    StepRepoPort,
    compute_idempotency_key,
    compute_step_id,
)
from packages.contracts.common import new_task_id, validate_ulid
from packages.contracts.step import StepStatus


class _SampleMode(StrEnum):
    fast = "fast"


class _SampleModel(BaseModel):
    path: str
    count: int


@dataclass
class _StoredStepRow:
    id: str
    task_id: str
    seq: int
    tool: str
    idempotency_key: str
    status: StepStatus = StepStatus.running
    result_ref: str | None = None
    duration_ms: int | None = None
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: Decimal = Decimal("0")
    args: dict[str, Any] = field(default_factory=dict)


class _FakeStepRepo:
    def __init__(self) -> None:
        self.rows_by_id: dict[str, _StoredStepRow] = {}
        self.created_calls: list[str] = []
        self.finished_calls: list[tuple[str, StepStatus]] = []

    async def get_by_idempotency_key(self, task_id: str, key: str) -> Any | None:
        for row in self.rows_by_id.values():
            if row.task_id == task_id and row.idempotency_key == key:
                return row
        return None

    async def list_by_task(self, task_id: str) -> list[Any]:
        return [r for r in self.rows_by_id.values() if r.task_id == task_id]

    async def create(self, **kwargs: Any) -> _StoredStepRow:
        sid = str(kwargs["step_id"])
        row = _StoredStepRow(
            id=sid,
            task_id=str(kwargs["task_id"]),
            seq=int(kwargs["seq"]),
            tool=str(kwargs["tool"]),
            idempotency_key=str(kwargs["idempotency_key"]),
            status=kwargs.get("status", StepStatus.running),
            args=dict(kwargs.get("args", {})),
        )
        self.rows_by_id[sid] = row
        self.created_calls.append(sid)
        return row

    async def finish(self, step_id: str, **kwargs: Any) -> _StoredStepRow:
        row = self.rows_by_id[step_id]
        for k, v in kwargs.items():
            if hasattr(row, k):
                setattr(row, k, v)
        self.finished_calls.append((step_id, row.status))
        return row


def test_deterministic_key_and_step_id_invariance() -> None:
    """Canonical payload ignores dict key order and hashes rich Python types."""
    tid = new_task_id()
    args_a = {
        "b": Decimal("1.50"),
        "a": _SampleModel(path="out.txt", count=2),
        "m": _SampleMode.fast,
        "tags": {"x", "a"},
    }
    args_b = {
        "tags": {"a", "x"},
        "m": _SampleMode.fast,
        "a": _SampleModel(path="out.txt", count=2),
        "b": Decimal("1.50"),
    }
    k1 = compute_idempotency_key(tid, 1, "file_write", args_a)
    k2 = compute_idempotency_key(tid, 1, "file_write", args_b)
    assert k1 == k2
    assert k1.startswith("step:") and len(k1) == 69

    sid1 = compute_step_id(tid, 1, "file_write", args_a)
    sid2 = compute_step_id(tid, 1, "file_write", args_b)
    assert sid1 == sid2
    assert validate_ulid(str(sid1)) == str(sid1)

    assert compute_idempotency_key(tid, 2, "file_write", args_a) != k1
    assert compute_idempotency_key(tid, 1, "shell_exec", args_a) != k1


async def test_resume_does_not_replay_completed_or_skipped_tools() -> None:
    """Completed/skipped steps short-circuit across both memory and resumed repo."""
    tid = new_task_id()
    repo = _FakeStepRepo()
    assert isinstance(repo, StepRepoPort)

    executions = 0

    async def run_tool(_sid: Any) -> dict[str, Any]:
        nonlocal executions
        executions += 1
        return {"result_ref": "s3://out/1", "duration_ms": 42, "cost_usd": "0.02"}

    store1 = StepIdempotencyStore()
    first = await store1.execute_idempotent(
        task_id=tid,
        seq=1,
        tool="shell_exec",
        args={"cmd": "ls"},
        executor=run_tool,
        step_repo=repo,
    )
    assert first.replayed is False
    assert first.status == StepStatus.completed
    assert first.cost_usd == Decimal("0.02")
    assert executions == 1

    # Immediate repeat hits in-memory cache
    second = await store1.execute_idempotent(
        task_id=tid,
        seq=1,
        tool="shell_exec",
        args={"cmd": "ls"},
        executor=run_tool,
        step_repo=repo,
    )
    assert second.replayed is True
    assert second.step_id == first.step_id
    assert executions == 1

    # Fresh store after worker restart warms / queries DB without re-running executor
    skipped_id = str(compute_step_id(tid, 2, "notify_user", {"msg": "hi"}))
    skipped_key = compute_idempotency_key(tid, 2, "notify_user", {"msg": "hi"})
    repo.rows_by_id[skipped_id] = _StoredStepRow(
        id=skipped_id,
        task_id=str(tid),
        seq=2,
        tool="notify_user",
        idempotency_key=skipped_key,
        status=StepStatus.skipped,
    )

    resumed = StepIdempotencyStore()
    loaded = await resumed.warm_from_repo(tid, repo)
    assert loaded == 2
    replayed_db = await resumed.execute_idempotent(
        task_id=tid,
        seq=1,
        tool="shell_exec",
        args={"cmd": "ls"},
        executor=run_tool,
        step_repo=repo,
    )
    assert replayed_db.replayed is True
    assert replayed_db.result_ref == "s3://out/1"
    chk = await resumed.check_step(tid, 2, "notify_user", {"msg": "hi"}, step_repo=repo)
    assert chk is not None and chk.status == StepStatus.skipped
    assert executions == 1


async def test_failed_step_is_recorded_and_can_retry_on_resume() -> None:
    """Failed steps persist StepStatus.failed cleanly and retry until completed."""
    tid = new_task_id()
    repo = _FakeStepRepo()
    attempts = 0

    async def flaky_executor(_sid: Any) -> dict[str, Any]:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("transient network error")
        return {"duration_ms": 15}

    store1 = StepIdempotencyStore()
    with pytest.raises(RuntimeError, match="transient network error"):
        await store1.execute_idempotent(
            task_id=tid,
            seq=1,
            tool="web_fetch",
            args={"url": "https://x"},
            executor=flaky_executor,
            step_repo=repo,
        )

    assert len(repo.created_calls) == 1
    assert repo.finished_calls == [(repo.created_calls[0], StepStatus.failed)]

    # Resume retries the failed step rather than skipping it
    store2 = StepIdempotencyStore()
    assert await store2.warm_from_repo(tid, repo) == 0
    retried: CachedStepOutcome = await store2.execute_idempotent(
        task_id=tid,
        seq=1,
        tool="web_fetch",
        args={"url": "https://x"},
        executor=flaky_executor,
        step_repo=repo,
    )
    assert attempts == 2
    assert retried.replayed is False
    assert retried.status == StepStatus.completed
    assert len(repo.created_calls) == 1
