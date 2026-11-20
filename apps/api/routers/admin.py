"""Admin operational router: GET /v1/admin/tasks, GET /v1/admin/sandboxes, POST kill.

Callers: apps.api.main, operator CLI/dashboard, and admin router unit tests.
Constraints: Every route requires role == 'admin' via require_admin (403 otherwise).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from apps.api.deps import AuthenticatedUser, get_pagination, get_uow, require_admin
from apps.api.routers.share import task_to_summary
from packages.contracts.api import AdminKillResponse, Page, PageParams, TaskSummary
from packages.contracts.common import SandboxId, TaskId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.sandbox import SandboxInfo, SandboxStatus
from packages.contracts.task import TERMINAL_TASK_STATUSES, TaskStatus
from packages.db.models import SandboxModel, TaskModel
from packages.db.repositories.base import ensure_utc

router = APIRouter(prefix="/v1/admin", tags=["admin"])


def sandbox_to_info(row: Any) -> SandboxInfo:
    """Convert a SandboxModel or stub into a SandboxInfo DTO."""
    created = getattr(row, "created_at", None) or datetime.now(UTC)
    expires = getattr(row, "expires_at", None)
    tid = getattr(row, "task_id", None) or "unassigned"
    return SandboxInfo(
        id=SandboxId(str(row.id)),
        task_id=TaskId(str(tid)),
        provider=str(getattr(row, "provider", "docker")),
        external_id=str(getattr(row, "external_id", row.id)),
        status=SandboxStatus(str(getattr(row, "status", "ready"))),
        endpoint=getattr(row, "endpoint", None),
        created_at=ensure_utc(created),
        expires_at=ensure_utc(expires) if isinstance(expires, datetime) else None,
    )


@router.get("/tasks", response_model=Page[TaskSummary])
async def admin_list_tasks(
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
    page: Annotated[PageParams, Depends(get_pagination)],
    status: Annotated[TaskStatus | None, Query()] = None,
    user_id: Annotated[str | None, Query()] = None,
) -> Page[TaskSummary]:
    """List tasks across all tenants for operational inspection."""
    _ = admin
    if hasattr(uow.tasks, "admin_list"):
        res = await uow.tasks.admin_list(
            status=status, user_id=user_id, cursor=page.cursor, limit=page.limit
        )
        return Page[TaskSummary](
            items=[task_to_summary(t) for t in res.items],
            next_cursor=res.next_cursor,
            has_more=res.has_more,
        )

    criteria: list[Any] = []
    if status is not None:
        criteria.append(TaskModel.status == status.value)
    if user_id is not None:
        criteria.append(TaskModel.user_id == user_id)
    kp = await uow.tasks.paginate(
        cursor=page.cursor,
        limit=page.limit,
        criteria=criteria,
        order_column=TaskModel.created_at,
        id_column=TaskModel.id,
        descending=True,
    )
    return Page[TaskSummary](
        items=[task_to_summary(t) for t in kp.items],
        next_cursor=kp.next_cursor,
        has_more=kp.has_more,
    )


@router.get("/sandboxes", response_model=list[SandboxInfo])
async def admin_list_sandboxes(
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
    status: Annotated[SandboxStatus | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[SandboxInfo]:
    """List active, warm-pool, or stopped sandboxes for operator inspection."""
    _ = admin
    if hasattr(uow.sandboxes, "admin_list_sandboxes"):
        rows = await uow.sandboxes.admin_list_sandboxes(status=status, limit=limit)
    else:
        criteria = [SandboxModel.status == status.value] if status is not None else []
        rows = await uow.sandboxes.list(*criteria, limit=limit)
    return [sandbox_to_info(r) for r in rows]


@router.post("/tasks/{task_id}/kill", response_model=AdminKillResponse)
async def admin_kill_task(
    task_id: str,
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
) -> AdminKillResponse:
    """Force-terminate a running or queued task and stop its attached sandbox."""
    task = await uow.tasks.get(task_id)
    if task is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found.")

    cur_status = TaskStatus(str(task.status))
    final_status = cur_status
    if cur_status not in TERMINAL_TASK_STATUSES:
        updated = await uow.tasks.transition(task.id, cur_status, TaskStatus.cancelled)
        final_status = (
            TaskStatus(str(updated.status))
            if updated is not None
            else TaskStatus.cancelled
        )

    sbx_id = getattr(task, "sandbox_id", None)
    if sbx_id and hasattr(uow, "sandboxes") and hasattr(uow.sandboxes, "set_status"):
        await uow.sandboxes.set_status(sbx_id, SandboxStatus.stopped)

    audit = getattr(uow, "audit", None)
    if audit is not None and hasattr(audit, "record"):
        await audit.record(
            admin.id,
            "admin.kill_task",
            task.id,
            {"previous_status": cur_status.value, "sandbox_id": sbx_id},
            None,
        )

    return AdminKillResponse(
        task_id=TaskId(str(task.id)),
        status=final_status,
        killed=True,
    )


__all__ = [
    "admin_kill_task",
    "admin_list_sandboxes",
    "admin_list_tasks",
    "router",
    "sandbox_to_info",
]
