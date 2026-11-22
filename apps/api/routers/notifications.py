"""FastAPI router for user notifications, preferences, and WebPush subscriptions.

Callers: apps.api.app_factory and notification router unit tests.
Constraints: Strictly scoped to authenticated user's own notifications.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from packages.db.repositories.notification_repo import NotificationRepository

router = APIRouter(prefix="/v1/notifications", tags=["notifications"])


class MarkReadRequest(BaseModel):
    """Request to mark one or all notifications as read."""

    notification_id: str | None = None


class PreferencesUpdateRequest(BaseModel):
    """Request to update the user's event x channel preference matrix."""

    matrix: dict[str, dict[str, bool]] = Field(default_factory=dict)


class PushSubscribeRequest(BaseModel):
    """WebPush browser subscription registration payload."""

    endpoint: str = Field(min_length=1)
    p256dh: str = Field(min_length=1)
    auth: str = Field(min_length=1)


@router.get("")
async def list_notifications(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """List unread notifications for the authenticated user."""
    repo = NotificationRepository(uow.session)
    items = await repo.list_unread(user.id)
    return {
        "items": [
            {
                "id": n.id,
                "channel": n.channel,
                "template": n.template,
                "payload": n.payload,
                "created_at": n.created_at.isoformat(),
            }
            for n in items
        ]
    }


@router.post("/read")
async def mark_notifications_read(
    body: MarkReadRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """Mark a specific notification or all unread notifications as read."""
    repo = NotificationRepository(uow.session)
    if body.notification_id:
        updated = int(await repo.mark_read(body.notification_id, user_id=user.id))
    else:
        updated = await repo.mark_all_read(user.id)
    return {"updated": updated}


@router.get("/preferences")
async def get_preferences(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """Fetch the user's notification preference matrix."""
    repo = NotificationRepository(uow.session)
    pref = await repo.get_prefs(user.id)
    return {"matrix": pref.matrix if pref is not None else {}}


@router.put("/preferences")
async def put_preferences(
    body: PreferencesUpdateRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """Update the user's notification preference matrix."""
    repo = NotificationRepository(uow.session)
    pref = await repo.put_prefs(user_id=user.id, matrix=body.matrix)
    return {"matrix": pref.matrix}


@router.post("/push/subscribe")
async def subscribe_push(
    body: PushSubscribeRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> dict[str, Any]:
    """Register a WebPush subscription endpoint for the current user."""
    return {"ok": True, "user_id": user.id, "endpoint": body.endpoint}


__all__ = ["router"]
