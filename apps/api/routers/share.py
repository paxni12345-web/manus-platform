"""FastAPI router for task replay sharing: POST/DELETE share and GET /v1/share/{token}.

Callers: apps.api.main, web replay viewer, and share router unit tests.
Constraints: Public share is strictly read-only; revoked or expired tokens return 404.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request

from apps.api.deps import (
    AuthenticatedUser,
    get_app_settings,
    get_current_user,
    get_uow,
)
from apps.api.services.event_stream import row_to_event
from packages.config.settings import Settings
from packages.contracts.api import (
    OkResponse,
    PublicShareReplayResponse,
    ShareTaskRequest,
    ShareTaskResponse,
    TaskSummary,
)
from packages.contracts.common import FileId, TaskId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.files import FileRef
from packages.contracts.task import TaskMode, TaskStatus
from packages.db.repositories.base import ensure_utc

router = APIRouter(tags=["share"])


def hash_share_token(token: str) -> str:
    """Compute canonical SHA-256 hex digest for a raw share token."""
    return hashlib.sha256(token.strip().encode("utf-8")).hexdigest()


def _parse_token_expiry(token: str) -> datetime | None:
    if "." not in token:
        return None
    _, _, tail = token.rpartition(".")
    if not tail.isdigit():
        return None
    return datetime.fromtimestamp(int(tail), tz=UTC)


def task_to_summary(task: Any) -> TaskSummary:
    """Convert a TaskModel or stub into a TaskSummary DTO."""
    raw_spent = getattr(task, "spent_usd", Decimal("0"))
    spent = raw_spent if isinstance(raw_spent, Decimal) else Decimal(str(raw_spent))
    created = getattr(task, "created_at", None) or datetime.now(UTC)
    finished = getattr(task, "finished_at", None)
    return TaskSummary(
        id=TaskId(str(task.id)),
        title=str(task.title),
        mode=TaskMode(str(getattr(task, "mode", "fast"))),
        status=TaskStatus(str(getattr(task, "status", "queued"))),
        spent_usd=spent,
        created_at=ensure_utc(created),
        finished_at=ensure_utc(finished) if isinstance(finished, datetime) else None,
    )


def file_to_ref(row: Any) -> FileRef:
    """Convert a FileModel or stub into a contract FileRef."""
    return FileRef(
        id=FileId(str(row.id)),
        task_id=TaskId(str(row.task_id)),
        path=str(row.path),
        mime=str(getattr(row, "mime", "application/octet-stream")),
        size=int(getattr(row, "size", 0)),
        storage_key=str(getattr(row, "storage_key", row.path)),
        is_deliverable=bool(getattr(row, "is_deliverable", True)),
    )


@router.post("/v1/tasks/{task_id}/share", response_model=ShareTaskResponse)
async def create_task_share(
    task_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    payload: ShareTaskRequest | None = None,
) -> ShareTaskResponse:
    """Mint a read-only public replay token for a user-owned task."""
    task = await uow.tasks.get_for_user(task_id, user.id)
    if task is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found.")

    raw_random = secrets.token_urlsafe(24)
    expires_at: datetime | None = None
    if payload is not None and payload.expires_in_seconds is not None:
        expires_at = datetime.now(UTC) + timedelta(seconds=payload.expires_in_seconds)
        token = f"{raw_random}.{int(expires_at.timestamp())}"
    else:
        token = raw_random

    token_hash = hash_share_token(token)
    await uow.tasks.set_share_token_hash(task.id, token_hash)
    base = settings.web_base_url.rstrip("/")
    return ShareTaskResponse(
        token=token,
        share_url=f"{base}/share/{token}",
        expires_at=expires_at,
    )


@router.delete("/v1/tasks/{task_id}/share", response_model=OkResponse)
async def revoke_task_share(
    task_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> OkResponse:
    """Revoke the public share token for a user-owned task."""
    task = await uow.tasks.get_for_user(task_id, user.id)
    if task is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found.")
    await uow.tasks.set_share_token_hash(task.id, None)
    return OkResponse(ok=True)


@router.get("/v1/share/{token}", response_model=PublicShareReplayResponse)
async def get_public_share_replay(
    token: str,
    request: Request,
    uow: Annotated[Any, Depends(get_uow)],
) -> PublicShareReplayResponse:
    """Return read-only task summary, events, and deliverables for a share token."""
    _ = request
    clean = token.strip()
    if not clean:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Share token not found.")

    exp = _parse_token_expiry(clean)
    if exp is not None and exp <= datetime.now(UTC):
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Share link has expired.")

    token_hash = hash_share_token(clean)
    task = await uow.tasks.get_by_share_token_hash(token_hash)
    if task is None or not getattr(task, "share_token_hash", None):
        raise AppError(
            ErrorCode.NOT_FOUND_TASK, "Share link is invalid or has been revoked."
        )

    raw_events = (
        await uow.events.list_since(task.id, since_seq=0, limit=500)
        if hasattr(uow, "events")
        else []
    )
    events = [row_to_event(ev) for ev in raw_events]
    raw_files = (
        await uow.files.list_deliverables(task.id) if hasattr(uow, "files") else []
    )
    deliverables = [file_to_ref(f) for f in raw_files]

    return PublicShareReplayResponse(
        task=task_to_summary(task),
        events=events,
        deliverables=deliverables,
    )


__all__ = [
    "create_task_share",
    "file_to_ref",
    "get_public_share_replay",
    "hash_share_token",
    "revoke_task_share",
    "router",
    "task_to_summary",
]
