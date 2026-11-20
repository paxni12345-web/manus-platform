"""FastAPI router for GET /v1/usage returning tenant QuotaState and CostBreakdown.

Callers: apps.api.main, web usage dashboard, and router unit tests.
Constraints: Scopes ledger queries strictly to the authenticated user.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user, get_uow
from apps.api.services.usage_service import UsageService
from packages.contracts.api import UsageResponse

router = APIRouter(prefix="/v1/usage", tags=["usage"])


def get_usage_service(request: Request) -> UsageService:
    """Resolve UsageService from app state or instantiate default service."""
    if (svc := _state_attr(request, "usage_service")) is not None:
        return svc  # type: ignore[no-any-return]
    return UsageService()


@router.get("", response_model=UsageResponse)
async def get_usage(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    service: Annotated[UsageService, Depends(get_usage_service)],
    start_at: Annotated[datetime | None, Query()] = None,
    end_at: Annotated[datetime | None, Query()] = None,
    task_id: Annotated[str | None, Query()] = None,
    tz: Annotated[str, Query()] = "UTC",
) -> UsageResponse:
    """Return current monthly quota status and aggregated USD cost breakdown."""
    return await service.get_usage_response(
        uow,
        user_id=user.id,
        plan_id=user.plan_id,
        start_at=start_at,
        end_at=end_at,
        task_id=task_id,
        tz=tz,
    )


__all__ = ["get_usage", "get_usage_service", "router"]
