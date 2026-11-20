"""Task lifecycle REST endpoints for creating, listing, inspecting, and cancel.

Delegates validation, quota enforcement, transactional persistence, and queue
dispatch to ``TaskService`` while enforcing authenticated owner scoping.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query

from apps.api.deps import (
    AuthenticatedUser,
    get_app_settings,
    get_current_user,
    get_pagination,
    get_redis,
    get_uow,
)
from apps.api.services.quota_service import QuotaService
from apps.api.services.task_queue_publisher import TaskQueuePublisher
from apps.api.services.task_service import TaskService
from packages.config.settings import Settings
from packages.contracts.api import (
    CancelTaskResponse,
    Page,
    PageParams,
    TaskDetailResponse,
    TaskResponse,
    TaskSummary,
)
from packages.contracts.task import CreateTaskRequest, TaskStatus
from packages.observability import get_request_id, get_trace_id

router = APIRouter(prefix="/v1/tasks", tags=["tasks"])


def _build_task_service(
    settings: Settings,
    redis: Any | None = None,
) -> TaskService:
    """Construct ``TaskService`` configured with active ``Settings``."""
    return TaskService(
        quota_service=QuotaService(redis_client=redis),
        settings=settings,
    )


@router.post("", status_code=201, response_model=TaskResponse)
async def create_task(
    body: CreateTaskRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    redis: Annotated[Any, Depends(get_redis)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> TaskResponse:
    """Create a new agent task, persist initial message, and enqueue worker run."""
    service = _build_task_service(settings, redis=redis)
    publisher = TaskQueuePublisher(redis)
    trace_id = get_trace_id() or get_request_id()
    return await service.create_task(
        uow,
        publisher,
        user_id=user.id,
        plan_id=user.plan_id,
        request=body,
        idempotency_key=idempotency_key,
        trace_id=trace_id,
    )


@router.get("", response_model=Page[TaskSummary])
async def list_tasks(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    page: Annotated[PageParams, Depends(get_pagination)],
    status: Annotated[TaskStatus | None, Query()] = None,
) -> Page[TaskSummary]:
    """List tasks belonging to the authenticated user using keyset pagination."""
    service = _build_task_service(settings)
    return await service.list_tasks(
        uow,
        user_id=user.id,
        status=status,
        cursor=page.cursor,
        limit=page.limit,
    )


@router.get("/{task_id}", response_model=TaskDetailResponse)
async def get_task(
    task_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TaskDetailResponse:
    """Fetch task details, conversation messages, and deliverable files."""
    service = _build_task_service(settings)
    return await service.get_task_detail(uow, task_id=task_id, user_id=user.id)


@router.post("/{task_id}/cancel", response_model=CancelTaskResponse)
async def cancel_task(
    task_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    redis: Annotated[Any, Depends(get_redis)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> CancelTaskResponse:
    """Cancel an owned task and dispatch queue + Pub/Sub cancellation signals."""
    service = _build_task_service(settings)
    publisher = TaskQueuePublisher(redis)
    trace_id = get_trace_id() or get_request_id()
    return await service.cancel_task(
        uow,
        publisher,
        task_id=task_id,
        user_id=user.id,
        redis_client=redis,
        idempotency_key=idempotency_key,
        trace_id=trace_id,
    )


__all__ = ["router"]
