"""Admin task operations router: list, inspect (steps + events), and kill.

Callers: apps.api.main, operator dashboard, and admin tasks unit tests.
Constraints: Enforces require_admin; kill audited via AdminService; <= 300 LOC.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, get_pagination, get_uow, require_admin
from apps.api.routers.share import task_to_summary
from apps.api.services.admin_service import AdminService
from packages.contracts.api import AdminKillResponse, Page, PageParams, TaskSummary
from packages.contracts.common import TaskId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.task import TaskStatus
from packages.db.models import TaskModel

router = APIRouter(prefix="/v1/admin/tasks", tags=["admin-tasks"])


class AdminStepInspectOut(BaseModel):
    """Step inspection snapshot."""

    id: str
    seq: int
    tool: str
    status: str
    duration_ms: int | None = None
    cost_usd: Decimal = Decimal("0")


class AdminEventInspectOut(BaseModel):
    """Event inspection snapshot."""

    id: str
    seq: int
    type: str
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AdminTaskInspectOut(BaseModel):
    """Detailed admin task inspection including steps and events."""

    task: TaskSummary
    sandbox_id: str | None = None
    steps: list[AdminStepInspectOut] = Field(default_factory=list)
    events: list[AdminEventInspectOut] = Field(default_factory=list)


class AdminKillIn(BaseModel):
    """Optional kill reason payload."""

    reason: str = Field(default="admin_kill", max_length=500)


def _to_step_out(row: Any) -> AdminStepInspectOut:
    raw_cost = getattr(row, "cost_usd", Decimal("0"))
    cost = raw_cost if isinstance(raw_cost, Decimal) else Decimal(str(raw_cost))
    return AdminStepInspectOut(
        id=str(row.id),
        seq=int(row.seq),
        tool=str(row.tool),
        status=str(row.status),
        duration_ms=getattr(row, "duration_ms", None),
        cost_usd=cost,
    )


def _to_event_out(row: Any) -> AdminEventInspectOut:
    return AdminEventInspectOut(
        id=str(row.id),
        seq=int(row.seq),
        type=str(row.type),
        payload=dict(getattr(row, "payload", {}) or {}),
        created_at=getattr(row, "created_at", None) or datetime.now(UTC),
    )


@router.get("", response_model=Page[TaskSummary])
async def admin_list_tasks(
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
    page: Annotated[PageParams, Depends(get_pagination)],
    status: Annotated[TaskStatus | None, Query()] = None,
    user_id: Annotated[str | None, Query()] = None,
) -> Page[TaskSummary]:
    """List tasks across all tenants."""
    _ = admin
    if hasattr(uow.tasks, "admin_list"):
        res = await uow.tasks.admin_list(
            status=status, user_id=user_id, cursor=page.cursor, limit=page.limit
        )
        return Page[TaskSummary](
            items=[task_to_summary(t) for t in res.items],
            next_cursor=getattr(res, "next_cursor", None),
            has_more=bool(getattr(res, "has_more", False)),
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


@router.get("/{task_id}", response_model=AdminTaskInspectOut)
@router.get("/{task_id}/inspect", response_model=AdminTaskInspectOut)
async def admin_inspect_task(
    task_id: str,
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
) -> AdminTaskInspectOut:
    """Inspect a task along with its recorded steps and events."""
    _ = admin
    task = await uow.tasks.get(task_id)
    if task is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found.")

    raw_steps: list[Any] = []
    if hasattr(uow, "steps"):
        if hasattr(uow.steps, "list_by_task"):
            raw_steps = list(await uow.steps.list_by_task(task_id))
        elif hasattr(uow.steps, "list"):
            raw_steps = list(await uow.steps.list(task_id=task_id))

    raw_events: list[Any] = []
    if hasattr(uow, "events"):
        if hasattr(uow.events, "list_after_seq"):
            raw_events = list(await uow.events.list_after_seq(task_id, after_seq=0))
        elif hasattr(uow.events, "list_by_task"):
            raw_events = list(await uow.events.list_by_task(task_id))
        elif hasattr(uow.events, "list"):
            raw_events = list(await uow.events.list(task_id=task_id))

    return AdminTaskInspectOut(
        task=task_to_summary(task),
        sandbox_id=getattr(task, "sandbox_id", None),
        steps=[_to_step_out(s) for s in raw_steps],
        events=[_to_event_out(e) for e in raw_events],
    )


@router.post("/{task_id}/kill", response_model=AdminKillResponse)
async def admin_kill_task(
    task_id: str,
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
    body: AdminKillIn | None = None,
) -> AdminKillResponse:
    """Force-cancel a task, stop its sandbox, and record an audit entry."""
    svc = AdminService()
    reason = body.reason if body is not None else "admin_kill"
    final_status, killed = await svc.kill_task(
        uow, admin=admin, task_id=task_id, reason=reason
    )
    return AdminKillResponse(
        task_id=TaskId(task_id),
        status=final_status,
        killed=killed,
    )


__all__ = [
    "AdminEventInspectOut",
    "AdminKillIn",
    "AdminStepInspectOut",
    "AdminTaskInspectOut",
    "admin_inspect_task",
    "admin_kill_task",
    "admin_list_tasks",
    "router",
]
