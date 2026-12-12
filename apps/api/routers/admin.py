"""Admin operational router: GET /v1/admin/tasks, GET /v1/admin/sandboxes, POST kill.

Callers: apps.api.main, operator CLI/dashboard, and admin router unit tests.
Constraints: Every route requires role == 'admin' via require_admin (403 otherwise).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from apps.api.deps import (
    AuthenticatedUser,
    _state_attr,
    get_optional_uow,
    get_pagination,
    get_uow,
    require_admin,
)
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


class AnnouncementCreateIn(BaseModel):
    """Payload to publish an operator announcement."""

    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=2000)
    variant: str = Field(default="info", pattern="^(info|warning|danger|success)$")
    active: bool = True


def _get_announcements_store(request: Request) -> list[dict[str, Any]]:
    store = _state_attr(request, "admin_announcements")
    if isinstance(store, list):
        return store
    created: list[dict[str, Any]] = []
    if getattr(request, "app", None) is not None:
        request.app.state.admin_announcements = created
    return created


@router.get("/overview")
async def admin_overview(
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any | None, Depends(get_optional_uow)],
) -> dict[str, Any]:
    """Return operational overview metrics for the Admin dashboard."""
    _ = admin
    running = 0
    queued = 0
    active_sbx = 0
    if uow is not None:
        if hasattr(uow, "tasks") and hasattr(uow.tasks, "admin_list"):
            tasks_res = await uow.tasks.admin_list(
                status=None, user_id=None, cursor=None, limit=200
            )
            for t in getattr(tasks_res, "items", ()):
                st = str(getattr(t, "status", ""))
                if st == "running":
                    running += 1
                elif st == "queued":
                    queued += 1
        if hasattr(uow, "sandboxes") and hasattr(uow.sandboxes, "admin_list_sandboxes"):
            sbx_rows = await uow.sandboxes.admin_list_sandboxes(status=None, limit=200)
            active_sbx = sum(
                1
                for s in sbx_rows
                if str(getattr(s, "status", "")) in {"running", "busy", "ready"}
            )
    return {
        "running_tasks": running,
        "queued_tasks": queued,
        "active_sandboxes": active_sbx,
        "cost_today_usd": "0.00",
        "error_rate_percent": 0.0,
    }


@router.get("/announcements")
def list_announcements(
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    store: Annotated[list[dict[str, Any]], Depends(_get_announcements_store)],
) -> dict[str, list[dict[str, Any]]]:
    """List platform announcements for the Admin console."""
    _ = admin
    return {"items": list(store)}


@router.post("/announcements")
def create_announcement(
    body: AnnouncementCreateIn,
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    store: Annotated[list[dict[str, Any]], Depends(_get_announcements_store)],
) -> dict[str, Any]:
    """Create a platform announcement."""
    _ = admin
    item = {
        "id": f"ann-{len(store) + 1}",
        "title": body.title,
        "body": body.body,
        "variant": body.variant,
        "active": body.active,
        "created_at": datetime.now(UTC).isoformat(),
    }
    store.append(item)
    return item


@router.get("/audit")
async def list_admin_audit_logs(
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any | None, Depends(get_optional_uow)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, list[dict[str, Any]]]:
    """List recent audit log entries for the Admin console."""
    _ = admin
    items: list[dict[str, Any]] = []
    if uow is not None and hasattr(uow, "audit") and hasattr(uow.audit, "list"):
        rows = await uow.audit.list(limit=limit)
        for r in rows:
            created = getattr(r, "created_at", None) or datetime.now(UTC)
            items.append(
                {
                    "id": str(getattr(r, "id", "")),
                    "actor_id": str(getattr(r, "actor", getattr(r, "actor_id", ""))),
                    "actor_email": str(getattr(r, "actor_email", "")),
                    "action": str(getattr(r, "action", "")),
                    "target_type": str(getattr(r, "target_type", "resource")),
                    "target_id": str(getattr(r, "target", getattr(r, "target_id", ""))),
                    "reason": getattr(r, "reason", None),
                    "created_at": (
                        created.isoformat()
                        if isinstance(created, datetime)
                        else str(created)
                    ),
                }
            )
    return {"items": items}


__all__ = [
    "admin_kill_task",
    "admin_list_sandboxes",
    "admin_list_tasks",
    "router",
    "sandbox_to_info",
]
