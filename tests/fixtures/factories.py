"""Reusable sync contract builders and async ORM factories for tests.

Callers: tests/unit/*, tests/security/*, and tests/integration/*.
Constraints: Never modifies tests/conftest.py; strict Python 3.12 typing; < 250 LOC.
"""

from __future__ import annotations

import hashlib
import itertools
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any

import packages.contracts as c
import packages.db.models as m

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from packages.contracts.events.union import AnyEvent

_SEQ = itertools.count(1)
_now = c.utc_now


def _n() -> int:
    return next(_SEQ)


def _mk[T](cls: Callable[..., T], base: dict[str, Any], kw: dict[str, Any]) -> T:
    return cls(**(base | kw))


def make_user_profile(**kw: Any) -> c.UserProfileResponse:
    i = _n()
    b: dict[str, Any] = {"id": c.new_user_id(), "email": f"u{i}@example.com"}
    b |= {"name": f"U{i}", "created_at": _now()}
    return _mk(c.UserProfileResponse, b, kw)


def make_task_budget(**kw: Any) -> c.TaskBudget:
    b = {"max_usd": Decimal("1.00"), "max_steps": 80, "max_seconds": 1800}
    return _mk(c.TaskBudget, b, kw)


def make_create_task_request(**kw: Any) -> c.CreateTaskRequest:
    b = {"prompt": "Analyze workspace", "budget": make_task_budget()}
    return _mk(c.CreateTaskRequest, b, kw)


def make_task(**kw: Any) -> c.Task:
    b: dict[str, Any] = {"id": c.new_task_id(), "user_id": c.new_user_id()}
    b |= {"title": f"Task {_n()}", "prompt": "Summarize", "created_at": _now()}
    b["budget"] = make_task_budget()
    return _mk(c.Task, b, kw)


def make_attachment_ref(**kw: Any) -> c.AttachmentRef:
    b = {"file_id": c.new_file_id(), "name": "a.txt", "mime": "text/plain", "size": 16}
    return _mk(c.AttachmentRef, b, kw)


def make_message(**kw: Any) -> c.Message:
    b: dict[str, Any] = {"id": c.new_message_id(), "task_id": c.new_task_id()}
    b |= {"role": "user", "content": "Hi", "created_at": _now()}
    return _mk(c.Message, b, kw)


def make_event(
    event_type: str = "task_started",
    *,
    payload: dict[str, Any] | None = None,
    **kw: Any,
) -> AnyEvent:
    d = {"mode": "fast", "prompt_preview": "hi"} if event_type == "task_started" else {}
    b = {"id": c.new_event_id(), "task_id": c.new_task_id(), "seq": _n(), "ts": _now()}
    b.update(type=event_type, payload=d if payload is None else payload)
    return c.parse_event(b | kw)


def make_step(**kw: Any) -> c.Step:
    b = {"id": c.new_step_id(), "task_id": c.new_task_id(), "seq": _n()}
    b["tool"] = "shell_exec"
    return _mk(c.Step, b, kw)


def make_file_ref(**kw: Any) -> c.FileRef:
    fid = kw.get("id", c.new_file_id())
    b = {"id": fid, "task_id": c.new_task_id(), "path": "out.md", "size": 32}
    b.update(mime="text/markdown", storage_key=f"tasks/t/{fid}/out.md")
    return _mk(c.FileRef, b, kw)


def make_tool_error(**kw: Any) -> c.ToolError:
    return _mk(c.ToolError, {"code": "TOOL_TIMEOUT", "message": "Timed out"}, kw)


def make_tool_result(**kw: Any) -> c.ToolResult:
    return _mk(c.ToolResult, {"ok": True, "output": "done"}, kw)


def make_checkpoint(**kw: Any) -> c.Checkpoint:
    tid, seq = kw.get("task_id", c.new_task_id()), kw.get("step_seq", 1)
    snap = c.AgentStateSnapshot(task_id=tid, step_seq=seq)
    return _mk(c.Checkpoint, {"task_id": tid, "step_seq": seq, "state": snap}, kw)


def make_sandbox_spec(**kw: Any) -> c.SandboxSpec:
    return _mk(c.SandboxSpec, {"image": "manus-sandbox:latest"}, kw)


def make_sandbox_info(**kw: Any) -> c.SandboxInfo:
    b: dict[str, Any] = {"id": c.new_sandbox_id(), "task_id": c.new_task_id()}
    b |= {"provider": "fake", "external_id": f"ext-{_n()}", "status": "ready"}
    b["created_at"] = _now()
    return _mk(c.SandboxInfo, b, kw)


def make_usage_record(**kw: Any) -> c.UsageRecord:
    b: dict[str, Any] = {"user_id": c.new_user_id(), "task_id": c.new_task_id()}
    b |= {"model": "claude-sonnet-4", "cost_usd": Decimal("0.005")}
    return _mk(c.UsageRecord, b, kw)


def make_quota_state(**kw: Any) -> c.QuotaState:
    b = {"user_id": c.new_user_id(), "monthly_limit_usd": Decimal("10.00")}
    return _mk(c.QuotaState, b, kw)


def make_queue_envelope(**kw: Any) -> c.QueueEnvelope:
    b = {"message_type": "task.run", "task_id": c.new_task_id()}
    b.update(idempotency_key=c.new_ulid(), trace_id=f"trc-{_n()}")
    return _mk(c.QueueEnvelope, b, kw)


def make_plan(**kw: Any) -> c.Plan:
    return _mk(c.Plan, {"items": [c.TodoItem(id="1", text="Inspect")]}, kw)


def make_api_key_summary(**kw: Any) -> c.ApiKeySummary:
    b: dict[str, Any] = {"id": c.new_api_key_id(), "name": "cli"}
    b |= {"prefix": f"mn_{_n():04d}", "scopes": ["tasks:read"], "created_at": _now()}
    return _mk(c.ApiKeySummary, b, kw)


def make_user_model(**kw: Any) -> m.UserModel:
    i = _n()
    b = {"id": c.new_user_id(), "email": f"u-{i}@example.com", "name": f"User {i}"}
    return _mk(m.UserModel, b, kw)


def make_task_model(**kw: Any) -> m.TaskModel:
    b = {"id": c.new_task_id(), "user_id": c.new_user_id(), "title": f"Task {_n()}"}
    b["prompt"] = "Run check"
    return _mk(m.TaskModel, b, kw)


def make_message_model(**kw: Any) -> m.MessageModel:
    b: dict[str, Any] = {"id": c.new_message_id(), "task_id": c.new_task_id()}
    b["content"] = [{"type": "text", "text": "hi"}]
    return _mk(m.MessageModel, b, kw)


def make_event_model(**kw: Any) -> m.EventModel:
    b = {"id": c.new_event_id(), "task_id": c.new_task_id(), "seq": _n()}
    b.update(type="task_started", payload={"mode": "fast"})
    return _mk(m.EventModel, b, kw)


def make_step_model(**kw: Any) -> m.StepModel:
    b = {"id": c.new_step_id(), "task_id": c.new_task_id(), "seq": _n()}
    b["tool"] = "shell_exec"
    return _mk(m.StepModel, b, kw)


def make_file_model(**kw: Any) -> m.FileModel:
    fid = kw.get("id", c.new_file_id())
    b = {"id": fid, "task_id": c.new_task_id(), "path": "out.txt"}
    b.update(mime="text/plain", storage_key=f"t/{fid}/out.txt")
    return _mk(m.FileModel, b, kw)


def make_checkpoint_model(**kw: Any) -> m.CheckpointModel:
    b = {"task_id": c.new_task_id(), "step_seq": 1, "state": {"messages": []}}
    return _mk(m.CheckpointModel, b, kw)


def make_sandbox_model(**kw: Any) -> m.SandboxModel:
    b = {"id": c.new_sandbox_id(), "provider": "fake", "external_id": f"sb-{_n()}"}
    return _mk(m.SandboxModel, b, kw)


def make_api_key_model(**kw: Any) -> m.ApiKeyModel:
    i = _n()
    kh = hashlib.sha256(f"raw-{i}".encode()).hexdigest()
    b = {"id": c.new_api_key_id(), "user_id": c.new_user_id()}
    b.update(prefix=f"mn_{i:04d}", key_hash=kh)
    return _mk(m.ApiKeyModel, b, kw)


def make_approval_model(**kw: Any) -> m.ApprovalModel:
    exp = datetime.now(UTC) + timedelta(minutes=15)
    b: dict[str, Any] = {"id": c.new_approval_id(), "task_id": c.new_task_id()}
    b |= {"action": "rm -rf /tmp/d", "expires_at": exp}
    return _mk(m.ApprovalModel, b, kw)


def make_usage_model(**kw: Any) -> m.UsageLedgerModel:
    b = {"id": c.new_ulid(), "user_id": c.new_user_id(), "task_id": c.new_task_id()}
    b["model"] = "claude-sonnet-4"
    return _mk(m.UsageLedgerModel, b, kw)


async def persist_model[M](
    session: AsyncSession, model: M, *, commit: bool = False
) -> M:
    """Add an ORM model to `session`, flush, and optionally commit."""
    session.add(model)
    await session.flush()
    if commit:
        await session.commit()
    return model


make_task_step_model = make_step_model
make_artifact_file_model = make_file_model
