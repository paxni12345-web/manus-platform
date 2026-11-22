"""FastAPI router for public system status and per-user feature flags.

Callers: apps.api.app_factory and status unit tests.
Constraints: GET /v1/status is public and sanitized; GET /v1/flags requires auth.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from apps.api.services.status_service import StatusService
from packages.db.seeds.flags_seed import DEFAULT_FLAG_KEYS

router = APIRouter(tags=["status"])


def get_status_service(request: Request) -> StatusService:
    """Resolve StatusService from app.state or return default instance."""
    svc = _state_attr(request, "status_service")
    return svc if isinstance(svc, StatusService) else StatusService()


@router.get("/v1/status")
async def get_public_status(
    service: Annotated[StatusService, Depends(get_status_service)],
) -> dict[str, object]:
    """Return sanitized public operational status for platform dependencies."""
    report = await service.get_public_status()
    return {
        "overall": report.overall,
        "dependencies": [
            {"name": d.name, "status": d.status} for d in report.dependencies
        ],
    }


@router.get("/v1/flags")
async def get_user_flags(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[StatusService, Depends(get_status_service)],
) -> dict[str, dict[str, bool]]:
    """Return evaluated extension feature flags for the current user."""
    flags = await service.get_user_flags(
        keys=DEFAULT_FLAG_KEYS,
        user_id=user.id,
        plan_id=user.plan_id,
    )
    return {"flags": flags}


__all__ = ["get_status_service", "router"]
