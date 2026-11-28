"""Task orchestration service for creation, listing, detail, and cancellation."""

from __future__ import annotations

import contextlib
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import delete

from apps.api.services.quota_service import QuotaService
from apps.api.services.task_queue_publisher import TaskQueuePublisher
from packages.contracts import api as _api
from packages.contracts import common as _c
from packages.contracts import message as _msg
from packages.contracts import task as _task
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.events.base import EventType
from packages.db.models.message import MessageModel
from packages.db.models.task import TaskModel


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _dec(val: Any, default: str) -> Decimal:
    raw = default if val is None else val
    return raw if isinstance(raw, Decimal) else Decimal(str(raw))


async def resolve_attachment_refs(
    uow: Any, file_ids: Sequence[_c.FileId]
) -> list[dict[str, Any]]:
    """Resolve attachment ``FileId`` values into JSON ``AttachmentRef`` dicts."""
    repo, refs = getattr(uow, "files", None), []
    for fid in file_ids:
        row = (
            await repo.get(str(fid))
            if repo is not None and hasattr(repo, "get")
            else None
        )
        raw = str(getattr(row, "path", "") or fid) if row else str(fid)
        ref = _msg.AttachmentRef(
            file_id=_c.FileId(str(fid)),
            name=(raw.rsplit("/", 1)[-1] or str(fid)) if row else str(fid),
            mime=str(getattr(row, "mime", "application/octet-stream")),
            size=max(0, int(getattr(row, "size", 0))) if row else 0,
        )
        refs.append(ref.model_dump(mode="json"))
    return refs


def derive_task_title(prompt: str, *, max_len: int = 80) -> str:
    """Derive a concise single-line title from the user prompt."""
    first = " ".join(prompt.strip().splitlines()[:1]).strip() or "Untitled task"
    return first if len(first) <= max_len else f"{first[: max_len - 1].rstrip()}…"


def task_to_response(task: Any) -> _api.TaskResponse:
    """Map an ORM ``TaskModel`` or stub into ``TaskResponse``."""
    g = getattr
    fin, sbx = g(task, "finished_at", None), g(task, "sandbox_id", None)
    budget = _task.TaskBudget(
        max_usd=_dec(g(task, "budget_usd", None), "1.00"),
        max_steps=int(g(task, "budget_max_steps", 80)),
        max_seconds=int(g(task, "budget_max_seconds", 1800)),
    )
    return _api.TaskResponse(
        id=_c.TaskId(str(task.id)),
        user_id=_c.UserId(str(task.user_id)),
        title=str(task.title),
        prompt=str(task.prompt),
        mode=_task.TaskMode(str(g(task, "mode", "fast"))),
        status=_task.TaskStatus(str(g(task, "status", "queued"))),
        budget=budget,
        spent_usd=_dec(g(task, "spent_usd", None), "0"),
        sandbox_id=_c.SandboxId(str(sbx)) if sbx else None,
        created_at=_utc(g(task, "created_at", None) or datetime.now(UTC)),
        finished_at=_utc(fin) if isinstance(fin, datetime) else None,
    )


def message_to_contract(row: Any) -> _msg.Message:
    """Map an ORM ``MessageModel`` or stub into contract ``Message``."""
    atts = [
        a
        if isinstance(a, _msg.AttachmentRef)
        else _msg.AttachmentRef.model_validate(
            {"file_id": a, "name": a, "mime": "application/octet-stream", "size": 0}
            if isinstance(a, str)
            else a
        )
        for a in getattr(row, "attachments", ()) or ()
    ]
    ts = _utc(getattr(row, "created_at", None) or datetime.now(UTC))
    return _msg.Message(
        id=_c.MessageId(str(row.id)),
        task_id=_c.TaskId(str(row.task_id)),
        role=_msg.Role(str(row.role)),
        content=row.content,
        attachments=atts,
        created_at=ts,
    )


async def _require_owned_task(uow: Any, task_id: str, user_id: str) -> Any:
    task = await uow.tasks.get_for_user(task_id, user_id)
    if task is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found.")
    return task


class TaskService:
    """Application service coordinating task persistence, quotas, and queueing."""

    def __init__(
        self, *, quota_service: QuotaService | None = None, settings: Any = None
    ) -> None:
        self._quota, self._settings = quota_service or QuotaService(), settings

    async def create_task(
        self,
        uow: Any,
        publisher: TaskQueuePublisher,
        *,
        user_id: str,
        request: _task.CreateTaskRequest,
        plan_id: str | None = None,
        idempotency_key: str | None = None,
        trace_id: str | None = None,
    ) -> _api.TaskResponse:
        """Create task + initial message and enqueue worker run transactionally."""
        budget = request.budget or _task.TaskBudget()
        await self._quota.check_can_start_task(
            uow, user_id=user_id, requested_budget_usd=budget.max_usd, plan_id=plan_id
        )
        row = await uow.tasks.create(
            user_id=user_id,
            title=derive_task_title(request.prompt),
            prompt=request.prompt,
            mode=request.mode,
            budget_usd=budget.max_usd,
            budget_max_steps=budget.max_steps,
            budget_max_seconds=budget.max_seconds,
            status=_task.TaskStatus.queued,
        )
        await uow.messages.append(
            task_id=str(row.id),
            role=_msg.Role.user,
            content=request.prompt,
            attachments=await resolve_attachment_refs(uow, request.attachments),
        )
        await uow.flush()
        # Commit before enqueuing so fast workers never hit NOT_FOUND_TASK.
        await uow.commit()
        try:
            await publisher.enqueue_task_run(
                _c.TaskId(str(row.id)),
                idempotency_key=idempotency_key,
                trace_id=trace_id,
                payload={
                    "user_id": user_id,
                    "mode": request.mode.value,
                    "budget_usd": str(budget.max_usd),
                },
            )
        except Exception:
            task_id = str(row.id)
            await uow.session.execute(
                delete(MessageModel).where(MessageModel.task_id == task_id)
            )
            await uow.session.execute(
                delete(TaskModel).where(TaskModel.id == task_id)
            )
            await uow.commit()
            raise
        return task_to_response(row)

    async def list_tasks(
        self,
        uow: Any,
        *,
        user_id: str,
        status: _task.TaskStatus | None = None,
        cursor: str | None = None,
        limit: int = 20,
    ) -> _api.Page[_api.TaskSummary]:
        """List tasks belonging to ``user_id`` with optional status filter."""
        from apps.api.routers.share import task_to_summary

        p = await uow.tasks.list_by_user(
            user_id, status=status, cursor=cursor, limit=limit
        )
        return _api.Page[_api.TaskSummary](
            items=[task_to_summary(r) for r in p.items],
            next_cursor=p.next_cursor,
            has_more=p.has_more,
        )

    async def get_task_detail(
        self, uow: Any, *, task_id: str, user_id: str
    ) -> _api.TaskDetailResponse:
        """Fetch full task detail, messages, and deliverables for ``user_id``."""
        from apps.api.routers.share import file_to_ref

        task = await _require_owned_task(uow, task_id, user_id)
        msgs = await uow.messages.list_for_task(str(task.id))
        files = await uow.files.list_deliverables(str(task.id))
        return _api.TaskDetailResponse(
            **task_to_response(task).model_dump(),
            messages=[message_to_contract(m) for m in msgs],
            deliverables=[file_to_ref(f) for f in files],
        )

    async def cancel_task(
        self,
        uow: Any,
        publisher: TaskQueuePublisher,
        *,
        task_id: str,
        user_id: str,
        redis_client: Any | None = None,
        reason: str = "user_requested",
        idempotency_key: str | None = None,
        trace_id: str | None = None,
    ) -> _api.CancelTaskResponse:
        """Cancel an owned task and dispatch queue + Pub/Sub signals cleanly."""
        task = await _require_owned_task(uow, task_id, user_id)
        tid, cur = _c.TaskId(str(task.id)), _task.TaskStatus(str(task.status))
        target, inv = _task.TaskStatus.cancelled, ErrorCode.INVALID_TRANSITION
        if cur == target:
            return _api.CancelTaskResponse(task_id=tid, status=target)
        if cur in _task.TERMINAL_TASK_STATUSES:
            raise AppError(inv, f"Cannot cancel '{cur.value}' task.")
        _task.validate_task_transition(cur, target)
        if not await uow.tasks.transition(
            str(tid), cur, target, finished_at=datetime.now(UTC)
        ):
            raise AppError(inv, "Task state changed concurrently.")
        pl = {"reason": reason}
        await uow.events.append(
            task_id=str(tid), event_type=EventType.task_cancelled, payload=pl
        )
        await uow.flush()
        await uow.commit()
        await publisher.enqueue_task_cancel(
            tid, reason=reason, idempotency_key=idempotency_key, trace_id=trace_id
        )
        if redis_client is not None and hasattr(redis_client, "publish"):
            msg = json.dumps({"task_id": str(tid), **pl})
            with contextlib.suppress(Exception):
                await redis_client.publish(f"task:{tid}:cancel", msg)
        return _api.CancelTaskResponse(task_id=tid, status=target)
