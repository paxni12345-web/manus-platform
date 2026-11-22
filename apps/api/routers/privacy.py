"""FastAPI router for PDPA/GDPR data export, deletion, and request status.

Callers: apps.api.app_factory and privacy router unit tests.
Constraints: Deletion requires explicit confirmation flag; scoped to current user.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user, get_uow
from apps.api.services.privacy_service import PrivacyService

router = APIRouter(prefix="/v1/privacy", tags=["privacy"])


class DeletePrivacyRequest(BaseModel):
    """Explicit confirmation payload for right-to-erasure requests."""

    confirm: bool = False


def get_privacy_service(request: Request) -> PrivacyService:
    """Resolve PrivacyService from app.state or return default instance."""
    svc = _state_attr(request, "privacy_service")
    return svc if isinstance(svc, PrivacyService) else PrivacyService()


@router.post("/export")
async def request_export(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    service: Annotated[PrivacyService, Depends(get_privacy_service)],
) -> dict[str, Any]:
    """Queue a personal data export job for the authenticated user."""
    job = await service.request_export(session=uow.session, user_id=user.id)
    return {"id": job.id, "kind": job.kind, "status": job.status}


@router.post("/delete")
async def request_deletion(
    body: DeletePrivacyRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    service: Annotated[PrivacyService, Depends(get_privacy_service)],
) -> dict[str, Any]:
    """Queue a personal data deletion job after explicit confirmation."""
    job = await service.request_deletion(
        session=uow.session, user_id=user.id, confirmed=body.confirm
    )
    return {"id": job.id, "kind": job.kind, "status": job.status}


@router.get("/requests")
async def list_requests(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    service: Annotated[PrivacyService, Depends(get_privacy_service)],
) -> dict[str, Any]:
    """List personal data export/deletion requests for the authenticated user."""
    jobs = await service.list_requests(session=uow.session, user_id=user.id)
    return {
        "items": [
            {
                "id": j.id,
                "kind": j.kind,
                "status": j.status,
                "artifact_key": j.artifact_key,
            }
            for j in jobs
        ]
    }


__all__ = ["get_privacy_service", "router"]
