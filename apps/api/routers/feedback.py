"""FastAPI router for `/v1/feedback` (submit and list task feedback).

Callers: apps.api.routers, web chat FeedbackBar, and unit tests.
Constraints: ADR-013 compliant; delegates to FeedbackService.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from apps.api.services.feedback_service import FeedbackService

router = APIRouter(prefix="/v1/feedback", tags=["feedback"])


class FeedbackIn(BaseModel):
    """Payload to submit task feedback."""

    task_id: str = Field(min_length=1)
    rating: Literal["up", "down"]
    comment: str = Field(default="", max_length=1000)
    tags: list[str] = Field(default_factory=list)


def get_feedback_service(request: Request) -> FeedbackService:
    """Resolve FeedbackService from app state or instantiate default."""
    if (svc := _state_attr(request, "feedback_service")) is not None:
        return svc  # type: ignore[no-any-return]
    created = FeedbackService()
    if getattr(request, "app", None) is not None:
        request.app.state.feedback_service = created
    return created


@router.post("")
def submit_feedback(
    body: FeedbackIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[FeedbackService, Depends(get_feedback_service)],
) -> dict[str, Any]:
    """Persist a user feedback signal."""
    rec = service.submit(
        task_id=body.task_id,
        user_id=user.id,
        rating=body.rating,
        comment=body.comment,
        tags=body.tags,
    )
    return asdict(rec)


@router.get("/{task_id}")
def list_task_feedback(
    task_id: str,
    _user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[FeedbackService, Depends(get_feedback_service)],
) -> dict[str, Any]:
    """List feedback records for `task_id`."""
    return {"items": [asdict(r) for r in service.list_for_task(task_id)]}


__all__ = ["FeedbackIn", "get_feedback_service", "router"]
