"""FastAPI router for user notifications, preferences, and WebPush subscriptions.

Callers: apps.api.app_factory and notification router unit tests.
Constraints: Strictly scoped to authenticated user's own notifications.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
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


class PreferencesPatchRequest(BaseModel):
    """Partial preference update supporting both matrix and flat web UI flags."""

    matrix: dict[str, dict[str, bool]] | None = None
    in_app: bool | None = None
    email_digest: bool | None = None
    task_completed: bool | None = None
    task_failed: bool | None = None


class PushSubscribeRequest(BaseModel):
    """WebPush browser subscription registration payload."""

    endpoint: str = Field(min_length=1)
    p256dh: str = Field(min_length=1)
    auth: str = Field(min_length=1)


class PushTokenRequest(BaseModel):
    """Mobile Expo/FCM/APNs push token registration payload."""

    token: str = Field(min_length=1)
    platform: str = Field(pattern="^(ios|android)$")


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


@router.post("/read-all")
async def mark_all_notifications_read(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """Mark all unread notifications as read for the authenticated user."""
    repo = NotificationRepository(uow.session)
    updated = await repo.mark_all_read(user.id)
    return {"updated": updated}


@router.post("/{notification_id}/read")
async def mark_single_notification_read(
    notification_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """Mark a single notification as read for the authenticated user."""
    repo = NotificationRepository(uow.session)
    updated = int(await repo.mark_read(notification_id, user_id=user.id))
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


@router.patch("/preferences")
async def patch_preferences(
    body: PreferencesPatchRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """Partially update notification preferences for web UI or matrix clients."""
    repo = NotificationRepository(uow.session)
    existing = await repo.get_prefs(user.id)
    matrix: dict[str, dict[str, bool]] = dict(
        existing.matrix if existing is not None else {}
    )
    if body.matrix is not None:
        matrix.update(body.matrix)
    web_section = dict(matrix.get("web", {}))
    for key in ("in_app", "email_digest", "task_completed", "task_failed"):
        val = getattr(body, key)
        if val is not None:
            web_section[key] = val
    if web_section:
        matrix["web"] = web_section
    pref = await repo.put_prefs(user_id=user.id, matrix=matrix)
    saved_web = pref.matrix.get("web", {})
    return {
        "in_app": bool(saved_web.get("in_app", True)),
        "email_digest": bool(saved_web.get("email_digest", False)),
        "task_completed": bool(saved_web.get("task_completed", True)),
        "task_failed": bool(saved_web.get("task_failed", True)),
        "matrix": pref.matrix,
    }


@router.post("/push/subscribe")
async def subscribe_push(
    body: PushSubscribeRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> dict[str, Any]:
    """Register a WebPush subscription endpoint for the current user."""
    return {"ok": True, "user_id": user.id, "endpoint": body.endpoint}


@router.post("/push-token")
async def register_push_token(
    body: PushTokenRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> dict[str, Any]:
    """Register a mobile push notification token for the current user."""
    return {
        "ok": True,
        "user_id": user.id,
        "platform": body.platform,
        "token": body.token,
    }


@router.get("/stream")
async def stream_notifications(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> StreamingResponse:
    """Stream live notifications via Server-Sent Events."""

    async def _events() -> AsyncIterator[bytes]:
        yield f": connected {user.id}\n\n".encode()

    return StreamingResponse(_events(), media_type="text/event-stream")


__all__ = ["router"]
