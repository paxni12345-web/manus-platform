"""FastAPI router for asynchronous video render job creation, status, and cancel.

Callers: apps.api.app_factory, Web video timeline UI, API unit tests.
Constraints: Never imports agent_core, tools, llm, context, or sandbox; <= 300 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.realtime import RenderJobState

router = APIRouter(prefix="/v1/render-jobs", tags=["render-jobs"])


class CreateRenderJobIn(BaseModel):
    """Payload to enqueue an asynchronous video timeline render job."""

    task_id: str = Field(min_length=2, max_length=64)
    timeline_spec: dict[str, Any] = Field(default_factory=dict)
    estimated_cost: Decimal = Field(default=Decimal("1.000000"), ge=Decimal("0"))


@dataclass(slots=True)
class RenderJobStore:
    """In-memory store for render jobs and per-user credit balances."""

    jobs: dict[str, dict[str, Any]] = field(default_factory=dict)
    credits: dict[str, Decimal] = field(default_factory=dict)
    default_credit: Decimal = Decimal("10.000000")


def _get_store(request: Request) -> RenderJobStore:
    store = _state_attr(request, "render_job_store")
    if isinstance(store, RenderJobStore):
        return store
    created = RenderJobStore()
    if getattr(request, "app", None) is not None:
        request.app.state.render_job_store = created
    return created


def _require_owned_job(
    store: RenderJobStore, job_id: str, user_id: str
) -> dict[str, Any]:
    job = store.jobs.get(job_id)
    if job is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Render job not found.")
    if job.get("user_id") != user_id:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "Forbidden: render job belongs to another user.",
        )
    return job


@router.post("")
def create_render_job(
    body: CreateRenderJobIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[RenderJobStore, Depends(_get_store)],
) -> dict[str, Any]:
    """Create a render job if the user has sufficient credit/budget."""
    balance = store.credits.get(user.id, store.default_credit)
    if balance < body.estimated_cost:
        raise AppError(
            ErrorCode.QUOTA_EXCEEDED,
            "Insufficient credit balance for video render job.",
            details={
                "required": str(body.estimated_cost),
                "available": str(balance),
            },
        )

    store.credits[user.id] = balance - body.estimated_cost
    job_id = new_ulid()
    record = {
        "job_id": job_id,
        "task_id": body.task_id,
        "user_id": user.id,
        "timeline_spec": dict(body.timeline_spec),
        "state": RenderJobState.queued.value,
        "output_key": None,
        "cost": str(body.estimated_cost),
        "ai_watermarked": True,
        "created_at": utc_now().isoformat(),
    }
    store.jobs[job_id] = record
    return record


@router.get("/{job_id}")
def get_render_job(
    job_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[RenderJobStore, Depends(_get_store)],
) -> dict[str, Any]:
    """Fetch status and metadata for an owned render job."""
    return _require_owned_job(store, job_id, user.id)


@router.post("/{job_id}/cancel")
def cancel_render_job(
    job_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[RenderJobStore, Depends(_get_store)],
) -> dict[str, Any]:
    """Cancel a queued or running render job."""
    job = _require_owned_job(store, job_id, user.id)
    if job["state"] in (
        RenderJobState.completed.value,
        RenderJobState.cancelled.value,
    ):
        raise AppError(
            ErrorCode.INVALID_TRANSITION,
            f"Cannot cancel render job in state '{job['state']}'.",
        )
    job["state"] = RenderJobState.cancelled.value
    return job


__all__ = ["CreateRenderJobIn", "RenderJobStore", "router"]
