"""API key management router (`GET/POST/DELETE /v1/api-keys`).

Exposes user-scoped API key listing, creation returning the plaintext secret
once only, and owner-enforced revocation with IDOR isolation.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status

from apps.api.deps import get_app_settings, get_uow
from apps.api.middleware.auth import AuthPrincipal, require_auth
from apps.api.services.api_key_service import ApiKeyService
from packages.config.settings import Settings
from packages.contracts.api import (
    ApiKeySummary,
    CreateApiKeyRequest,
    CreateApiKeyResponse,
    OkResponse,
)
from packages.db.unit_of_work import UnitOfWork

router = APIRouter(prefix="/v1/api-keys", tags=["api-keys"])


def get_api_key_service(
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> ApiKeyService:
    """FastAPI dependency returning `ApiKeyService` configured from settings."""
    return ApiKeyService(settings)


PrincipalDep = Annotated[AuthPrincipal, Depends(require_auth)]
UowDep = Annotated[UnitOfWork, Depends(get_uow)]
KeySvcDep = Annotated[ApiKeyService, Depends(get_api_key_service)]


def _client_ip(request: Request) -> str | None:
    if fwd := request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip():
        return fwd
    return request.client.host if request.client else None


@router.get("", response_model=list[ApiKeySummary])
async def list_api_keys(
    principal: PrincipalDep, uow: UowDep, service: KeySvcDep
) -> list[ApiKeySummary]:
    """List non-secret API key metadata owned by the authenticated user."""
    return await service.list_keys(uow, user_id=principal.user_id)


@router.post(
    "", response_model=CreateApiKeyResponse, status_code=status.HTTP_201_CREATED
)
async def create_api_key(
    payload: CreateApiKeyRequest,
    request: Request,
    principal: PrincipalDep,
    uow: UowDep,
    service: KeySvcDep,
) -> CreateApiKeyResponse:
    """Mint a new API key and return its plaintext secret exactly once."""
    return await service.create_key(
        uow,
        user_id=principal.user_id,
        user_role=principal.role,
        payload=payload,
        ip=_client_ip(request),
    )


@router.delete("/{key_id}", response_model=OkResponse)
async def revoke_api_key(
    key_id: str,
    request: Request,
    principal: PrincipalDep,
    uow: UowDep,
    service: KeySvcDep,
) -> OkResponse:
    """Revoke an API key owned by the authenticated user (404 on IDOR)."""
    return await service.revoke_key(
        uow,
        user_id=principal.user_id,
        api_key_id=key_id,
        ip=_client_ip(request),
    )
