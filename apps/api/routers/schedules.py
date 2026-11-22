"""FastAPI router for `/v1/schedules` (create, list, pause/resume, delete).

Callers: apps.api.routers, web schedules UI, and unit tests.
Constraints: ADR-013 compliant; user-scoped schedules.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(prefix="/v1/schedules", tags=["schedules"])


class ScheduleCreateIn(BaseModel):
    """Payload to create a cron schedule."""

    name: str = Field(min_length=1, max_length=100)
    cron_expr: str = Field(min_length=5, max_length=64)
    timezone: str = Field(default="Asia/Bangkok")
    prompt: str = Field(min_length=1, max_length=4000)


def _get_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "schedules_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.schedules_store = created
    return created


@router.get("")
def list_schedules(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """List schedules owned by the authenticated user."""
    return {"schedules": [v for v in store.values() if v.get("user_id") == user.id]}


@router.post("")
def create_schedule(
    body: ScheduleCreateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """Create a new enabled cron schedule."""
    sid = f"sched-{len(store) + 1}"
    rec = {"id": sid, "user_id": user.id, "enabled": True, **body.model_dump()}
    store[sid] = rec
    return rec


@router.delete("/{schedule_id}")
def delete_schedule(
    schedule_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, bool]:
    """Delete a schedule owned by the authenticated user."""
    rec = store.get(schedule_id)
    if rec is None or rec.get("user_id") != user.id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Schedule not found")
    del store[schedule_id]
    return {"deleted": True}


__all__ = ["ScheduleCreateIn", "router"]
