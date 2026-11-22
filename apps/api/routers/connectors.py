"""FastAPI router for `/v1/connectors` (list, connect, OAuth callback, revoke).

Callers: apps.api.routers, web connectors UI, and unit tests.
Constraints: ADR-013 compliant; user-scoped + OrgPolicy enforced via ConnectorService.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from apps.api.services.connector_service import ConnectorService
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(prefix="/v1/connectors", tags=["connectors"])


class ConnectRequest(BaseModel):
    """Payload to connect a connector account."""

    connector_id: str = Field(min_length=1)
    scopes: list[str] = Field(default_factory=list)


def get_connector_service(request: Request) -> ConnectorService:
    """Resolve ConnectorService from app state or instantiate default."""
    if (svc := _state_attr(request, "connector_service")) is not None:
        return svc  # type: ignore[no-any-return]
    created = ConnectorService()
    if getattr(request, "app", None) is not None:
        request.app.state.connector_service = created
    return created


@router.get("")
def list_connectors(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[ConnectorService, Depends(get_connector_service)],
) -> dict[str, Any]:
    """List connected accounts for the authenticated user."""
    return {"accounts": service.list_accounts(user.id)}


@router.post("/connect")
def connect_connector(
    body: ConnectRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[ConnectorService, Depends(get_connector_service)],
) -> dict[str, Any]:
    """Connect a new connector account after OrgPolicy check."""
    return service.connect_account(
        user_id=user.id,
        connector_id=body.connector_id,
        scopes=body.scopes,
    )


@router.delete("/{account_id}")
def revoke_connector(
    account_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[ConnectorService, Depends(get_connector_service)],
) -> dict[str, bool]:
    """Revoke a connected account owned by the authenticated user."""
    if not service.revoke_account(user_id=user.id, account_id=account_id):
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Connector account not found")
    return {"revoked": True}


__all__ = ["ConnectRequest", "get_connector_service", "router"]
