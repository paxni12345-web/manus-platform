"""FastAPI router for presigned uploads and post-upload security scanning.

Callers: apps.api.main, web composer attachment uploader, and router tests.
Constraints: Scans uploaded bytes for MIME spoofing, zip bombs, and size limits.
"""

from __future__ import annotations

import base64
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request

from apps.api.deps import (
    AuthenticatedUser,
    _state_attr,
    get_app_settings,
    get_current_user,
    get_uow,
)
from apps.api.services.upload_service import UploadService
from packages.config.settings import Settings
from packages.contracts.api import (
    OkResponse,
    PresignedUploadResponse,
    UploadCompleteRequest,
)
from packages.contracts.files import FileRef, UploadRequest

router = APIRouter(prefix="/v1/uploads", tags=["uploads"])


def get_upload_service(
    request: Request,
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> UploadService:
    """Resolve shared UploadService from app state or create default instance."""
    if (svc := _state_attr(request, "upload_service")) is not None:
        return svc  # type: ignore[no-any-return]
    store = _state_attr(request, "object_store")
    svc = UploadService(
        settings, object_store=store if isinstance(store, dict) else None
    )
    if hasattr(getattr(request, "app", None), "state"):
        request.app.state.upload_service = svc
    return svc


@router.post("", response_model=PresignedUploadResponse, status_code=201)
async def create_presigned_upload(
    payload: UploadRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[UploadService, Depends(get_upload_service)],
) -> PresignedUploadResponse:
    """Validate upload metadata and return a presigned upload URL."""
    return service.request_presigned_upload(
        payload, user_id=user.id, plan_id=user.plan_id
    )


@router.put("/{file_id}/bytes", response_model=OkResponse)
async def upload_raw_bytes(
    file_id: str,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[UploadService, Depends(get_upload_service)],
) -> OkResponse:
    """Receive raw uploaded bytes for a staged upload ID."""
    body = await request.body()
    service.put_uploaded_bytes(file_id, body, user_id=user.id)
    return OkResponse(ok=True)


@router.post("/{file_id}/complete", response_model=FileRef)
async def complete_upload(
    file_id: str,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    service: Annotated[UploadService, Depends(get_upload_service)],
    payload: UploadCompleteRequest | None = None,
    task_id: Annotated[str | None, Query()] = None,
) -> FileRef:
    """Run security scanner on uploaded bytes and finalize FileRef."""
    inline_b64 = request.headers.get("x-upload-content-base64")
    inline_bytes = base64.b64decode(inline_b64) if inline_b64 else None
    ws_dir = _state_attr(request, "workspace_dir")
    return await service.complete_upload(
        file_id,
        user_id=user.id,
        plan_id=user.plan_id,
        data=inline_bytes,
        sha256=payload.sha256 if payload else None,
        task_id=task_id,
        uow=uow,
        workspace_dir=ws_dir,
    )


__all__ = [
    "complete_upload",
    "create_presigned_upload",
    "get_upload_service",
    "router",
    "upload_raw_bytes",
]
