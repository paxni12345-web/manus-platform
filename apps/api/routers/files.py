"""FastAPI router for task workspace files, signed downloads, and ZIP bundles.

Callers: apps.api.main, web file browser/artifact cards, and router unit tests.
Constraints: Enforces tenant ownership and hardened Content-Disposition/nosniff headers.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response

from apps.api.deps import (
    AuthenticatedUser,
    _state_attr,
    get_app_settings,
    get_current_user,
    get_uow,
)
from apps.api.services.file_service import FileService
from packages.config.settings import Settings
from packages.contracts.api import TaskFilesResponse
from packages.contracts.files import SignedUrl

router = APIRouter(tags=["files"])


def get_file_service(
    request: Request,
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> FileService:
    """Resolve shared FileService from app state or instantiate with settings."""
    if (svc := _state_attr(request, "file_service")) is not None:
        return svc  # type: ignore[no-any-return]
    store = _state_attr(request, "object_store")
    svc = FileService(settings, object_store=store if isinstance(store, dict) else None)
    if hasattr(getattr(request, "app", None), "state"):
        request.app.state.file_service = svc
    return svc


@router.get("/v1/tasks/{task_id}/files", response_model=TaskFilesResponse)
async def list_task_files(
    task_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    service: Annotated[FileService, Depends(get_file_service)],
    deliverables_only: Annotated[bool, Query()] = False,
) -> TaskFilesResponse:
    """List workspace files or deliverables for a user-owned task."""
    return await service.list_task_files(
        uow,
        task_id=task_id,
        user_id=user.id,
        deliverables_only=deliverables_only,
    )


async def _resolve_user(request: Request, uow: Any) -> AuthenticatedUser:
    override = getattr(request.app, "dependency_overrides", {}).get(get_current_user)
    if callable(override):
        res = override()
        return await res if hasattr(res, "__await__") else res  # type: ignore[no-any-return]
    return await get_current_user(
        authorization=request.headers.get("authorization"),
        access_token=request.cookies.get("access_token"),
        uow=uow,
        settings=get_app_settings(),
    )


@router.get("/v1/files/{file_id}", response_model=SignedUrl)
async def get_or_download_file(
    file_id: str,
    request: Request,
    uow: Annotated[Any, Depends(get_uow)],
    service: Annotated[FileService, Depends(get_file_service)],
    download: Annotated[bool, Query()] = False,
    sig: Annotated[str | None, Query()] = None,
    exp: Annotated[int | None, Query()] = None,
) -> Any:
    """Return a signed download URL or stream hardened file content."""
    if sig is not None or exp is not None:
        payload = await service.download_by_signed_url(
            uow, file_id=file_id, full_url=str(request.url)
        )
        return Response(
            content=payload.content,
            media_type=payload.file_ref.mime,
            headers=payload.headers,
        )

    user = await _resolve_user(request, uow)
    if download:
        payload = await service.download_file_for_user(
            uow, file_id=file_id, user_id=user.id
        )
        return Response(
            content=payload.content,
            media_type=payload.file_ref.mime,
            headers=payload.headers,
        )

    return await service.create_signed_download_url(
        uow, file_id=file_id, user_id=user.id
    )


@router.post("/v1/tasks/{task_id}/files/zip", response_model=SignedUrl)
async def create_task_files_zip(
    task_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    service: Annotated[FileService, Depends(get_file_service)],
) -> SignedUrl:
    """Bundle task deliverables into a ZIP archive and return a signed URL."""
    return await service.create_deliverables_zip(uow, task_id=task_id, user_id=user.id)


__all__ = [
    "create_task_files_zip",
    "get_file_service",
    "get_or_download_file",
    "list_task_files",
    "router",
]
