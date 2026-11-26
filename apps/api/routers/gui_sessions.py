"""FastAPI router for `/gui-sessions` (lifecycle, live stream token, takeover).

Callers: apps.api.routers, Next.js GUI pages/hook, and unit tests.
Constraints: Enforces owner IDOR checks and 401 on expired stream tokens.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from apps.api.services.gui_service import GuiService, GuiSessionStore
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.gui import GuiEnvKind, GuiTakeoverTrigger

router = APIRouter(prefix="/gui-sessions", tags=["gui-sessions"])


class CreateGuiSessionIn(BaseModel):
    """Payload to start a new interactive GUI session."""

    task_id: str = Field(min_length=1, max_length=128)
    env_kind: GuiEnvKind = GuiEnvKind.linux_desktop
    recording_key: str | None = Field(default=None, max_length=512)


class TakeoverActionIn(BaseModel):
    """Payload to transition GUI session takeover/pause/resume state."""

    action: Literal["takeover", "pause", "resume"] = "takeover"
    reason: GuiTakeoverTrigger = GuiTakeoverTrigger.manual


def _get_gui_service(request: Request) -> GuiService:
    svc = _state_attr(request, "gui_service")
    if isinstance(svc, GuiService):
        return svc
    store = _state_attr(request, "gui_session_store")
    if not isinstance(store, GuiSessionStore):
        store = GuiSessionStore()
        if getattr(request, "app", None) is not None:
            request.app.state.gui_session_store = store
    created = GuiService(store)
    if getattr(request, "app", None) is not None:
        request.app.state.gui_service = created
    return created


@router.post("", status_code=201)
def create_gui_session(
    body: CreateGuiSessionIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[GuiService, Depends(_get_gui_service)],
) -> dict[str, Any]:
    """Start a new GUI session for the authenticated user."""
    session = service.start_session(
        user_id=user.id,
        task_id=body.task_id,
        env_kind=body.env_kind,
        recording_key=body.recording_key,
    )
    return session.model_dump(mode="json")


@router.get("")
def list_gui_sessions(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[GuiService, Depends(_get_gui_service)],
    task_id: Annotated[str | None, Query()] = None,
) -> dict[str, Any]:
    """List GUI sessions owned by the authenticated user."""
    items = [
        s.model_dump(mode="json")
        for s in service.list_sessions(user.id, task_id=task_id)
    ]
    return {"items": items, "count": len(items)}


@router.get("/{session_id}")
def get_gui_session(
    session_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[GuiService, Depends(_get_gui_service)],
) -> dict[str, Any]:
    """Fetch a single GUI session if owned by the authenticated user."""
    session = service.get_session(session_id, user.id)
    steps = [s.model_dump(mode="json") for s in service.list_steps(session_id, user.id)]
    return {**session.model_dump(mode="json"), "steps": steps}


@router.delete("/{session_id}")
def delete_gui_session(
    session_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[GuiService, Depends(_get_gui_service)],
) -> dict[str, Any]:
    """Stop an owned GUI session."""
    return service.stop_session(session_id, user.id).model_dump(mode="json")


@router.post("/{session_id}/stream-token")
def create_stream_token(
    session_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[GuiService, Depends(_get_gui_service)],
    ttl_seconds: Annotated[int, Query(ge=1, le=300)] = 60,
) -> dict[str, Any]:
    """Mint a short-lived signed stream token for an owned GUI session."""
    token, expires_at = service.issue_stream_token(
        session_id, user.id, ttl_seconds=ttl_seconds
    )
    return {
        "session_id": session_id,
        "token": token,
        "expires_at": expires_at.isoformat(),
        "stream_url": f"/gui-sessions/{session_id}/stream?token={token}",
    }


@router.get("/{session_id}/stream")
def stream_gui_session(
    session_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[GuiService, Depends(_get_gui_service)],
    token: Annotated[str | None, Query()] = None,
) -> dict[str, Any]:
    """Authorize live stream access using a valid, non-expired stream token."""
    service.get_session(session_id, user.id)
    if not token:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Stream token is required.")
    verified = service.verify_stream_token(token, session_id)
    if verified["user_id"] != user.id:
        raise AppError(ErrorCode.AUTH_FORBIDDEN, "Stream token owner mismatch.")
    return {
        "session_id": session_id,
        "connected": True,
        "state": verified["state"],
        "expires_at": verified["expires_at"],
    }


@router.post("/{session_id}/takeover")
def takeover_gui_session(
    session_id: str,
    body: TakeoverActionIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[GuiService, Depends(_get_gui_service)],
) -> dict[str, Any]:
    """Pause, take over, or resume an owned GUI session."""
    updated = service.set_takeover(
        session_id, user.id, action=body.action, reason=body.reason
    )
    return updated.model_dump(mode="json")


__all__ = ["CreateGuiSessionIn", "TakeoverActionIn", "router"]
