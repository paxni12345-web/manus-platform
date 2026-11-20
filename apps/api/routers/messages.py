"""Task message follow-up endpoint for user replies, steer, and approvals.

Handles ``POST /v1/tasks/{task_id}/messages``, validating ownership, resolving
pending approvals without IDOR exposure, and waking paused ``waiting_user`` tasks.
"""

from __future__ import annotations

import contextlib
import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header

from apps.api.deps import (
    AuthenticatedUser,
    get_current_user,
    get_redis,
    get_uow,
)
from apps.api.services.event_stream import row_to_event
from apps.api.services.task_queue_publisher import TaskQueuePublisher
from apps.api.services.task_service import resolve_attachment_refs
from packages.contracts.api import OkResponse, PostTaskMessageRequest
from packages.contracts.common import TaskId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.message import Role
from packages.contracts.task import (
    TERMINAL_TASK_STATUSES,
    TaskStatus,
    validate_task_transition,
)
from packages.observability import get_request_id, get_trace_id

router = APIRouter(prefix="/v1/tasks", tags=["messages"])

TASK_EVENTS_CHANNEL_TEMPLATE = "task:{task_id}:events"
TASK_CONTROL_CHANNEL_TEMPLATE = "task:{task_id}:control"


async def _publish_event_best_effort(
    redis: Any,
    task_id: str,
    event_row: Any,
) -> None:
    """Publish a newly persisted event row to the task Redis Pub/Sub channel."""
    if redis is None or not hasattr(redis, "publish"):
        return
    contract_event = row_to_event(event_row)
    channel = TASK_EVENTS_CHANNEL_TEMPLATE.format(task_id=task_id)
    with contextlib.suppress(Exception):
        await redis.publish(channel, contract_event.model_dump_json())


async def _resolve_approval_for_task(
    uow: Any,
    *,
    task_id: str,
    user_id: str,
    body: PostTaskMessageRequest,
) -> Any | None:
    """Validate and resolve a pending approval strictly scoped to ``task_id``."""
    if body.approval_id is None:
        return None
    if body.approved is None:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "'approved' is required when 'approval_id' is provided.",
        )
    approval = await uow.approvals.get(body.approval_id)
    if approval is None or str(getattr(approval, "task_id", "")) != task_id:
        raise AppError(
            ErrorCode.NOT_FOUND_TASK,
            f"Approval {body.approval_id!r} not found for task.",
        )
    resolved = await uow.approvals.resolve(
        body.approval_id,
        approved=bool(body.approved),
        resolved_by=user_id,
    )
    return await uow.events.append(
        task_id=task_id,
        event_type=EventType.approval_resolved,
        payload={
            "approval_id": str(getattr(resolved, "id", body.approval_id)),
            "approved": bool(body.approved),
            "resolved_by": user_id,
        },
    )


@router.post("/{task_id}/messages", response_model=OkResponse)
async def post_task_message(
    task_id: str,
    body: PostTaskMessageRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    redis: Annotated[Any, Depends(get_redis)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> OkResponse:
    """Append a user message or approval decision and wake ``waiting_user`` tasks."""
    task = await uow.tasks.get_for_user(task_id, user.id)
    if task is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found.")

    current = TaskStatus(str(task.status))
    if current in TERMINAL_TASK_STATUSES:
        raise AppError(
            ErrorCode.INVALID_TRANSITION,
            f"Cannot post message to task in terminal status '{current.value}'.",
        )

    approval_ev = await _resolve_approval_for_task(
        uow,
        task_id=str(task.id),
        user_id=user.id,
        body=body,
    )
    att_payload = await resolve_attachment_refs(uow, body.attachments)
    msg = await uow.messages.append(
        task_id=str(task.id),
        role=Role.user,
        content=body.content,
        attachments=att_payload,
    )
    msg_ev = await uow.events.append(
        task_id=str(task.id),
        event_type=EventType.user_message,
        payload={"message_id": str(msg.id), "content": body.content},
    )

    if current == TaskStatus.waiting_user:
        validate_task_transition(current, TaskStatus.queued)
        updated = await uow.tasks.transition(
            str(task.id),
            TaskStatus.waiting_user,
            TaskStatus.queued,
        )
        if updated is None:
            raise AppError(
                ErrorCode.INVALID_TRANSITION,
                "Task state changed concurrently while resuming from wait.",
            )

    await uow.flush()

    trace_id = get_trace_id() or get_request_id()
    if current == TaskStatus.waiting_user:
        publisher = TaskQueuePublisher(redis)
        try:
            await publisher.enqueue_task_resume(
                TaskId(str(task.id)),
                idempotency_key=idempotency_key,
                trace_id=trace_id,
                payload={
                    "user_id": user.id,
                    "message_id": str(msg.id),
                    "approval_id": body.approval_id,
                    "approved": body.approved,
                },
            )
        except Exception:
            await uow.rollback()
            raise
    elif redis is not None and hasattr(redis, "publish"):
        ctrl_channel = TASK_CONTROL_CHANNEL_TEMPLATE.format(task_id=task.id)
        with contextlib.suppress(Exception):
            await redis.publish(
                ctrl_channel,
                json.dumps({"type": "user_message", "message_id": str(msg.id)}),
            )

    if approval_ev is not None:
        await _publish_event_best_effort(redis, str(task.id), approval_ev)
    await _publish_event_best_effort(redis, str(task.id), msg_ev)
    return OkResponse(ok=True)


__all__ = ["router"]
