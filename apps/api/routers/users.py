"""Current user profile router (`GET/PATCH /v1/me` and `/v1/users/me`).

Strictly scopes reads and locale/name preference updates to `principal.user_id`
so users can inspect and mutate only their own profile record.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request

from apps.api.deps import get_uow
from apps.api.middleware.auth import AuthPrincipal, require_auth
from apps.api.services.auth_service import user_to_profile
from packages.contracts.api import UpdateMeRequest, UserProfileResponse
from packages.contracts.errors import AppError, ErrorCode
from packages.db.unit_of_work import UnitOfWork

router = APIRouter(tags=["users"])
PrincipalDep = Annotated[AuthPrincipal, Depends(require_auth)]
UowDep = Annotated[UnitOfWork, Depends(get_uow)]


async def _load_active_user(uow: UnitOfWork, user_id: str) -> Any:
    user = await uow.users.get(user_id)
    if user is None or not user.is_active:
        raise AppError(
            ErrorCode.AUTH_UNAUTHORIZED, "Authenticated user not found or inactive."
        )
    return user


@router.get("/v1/me", response_model=UserProfileResponse)
@router.get("/v1/users/me", response_model=UserProfileResponse)
async def get_me(principal: PrincipalDep, uow: UowDep) -> UserProfileResponse:
    """Return the authenticated user's own profile."""
    user = await _load_active_user(uow, principal.user_id)
    return user_to_profile(user)


@router.patch("/v1/me", response_model=UserProfileResponse)
@router.patch("/v1/users/me", response_model=UserProfileResponse)
async def update_me(
    payload: UpdateMeRequest,
    request: Request,
    principal: PrincipalDep,
    uow: UowDep,
) -> UserProfileResponse:
    """Update the authenticated user's own display name and/or locale."""
    user = await _load_active_user(uow, principal.user_id)
    changed_fields: list[str] = []

    if payload.name is not None:
        clean_name = payload.name.strip()
        if not clean_name:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Display name must not be blank."
            )
        user.name = clean_name
        changed_fields.append("name")

    if payload.locale is not None:
        updated = await uow.users.update_locale(principal.user_id, payload.locale)
        if updated is not None:
            user = updated
        else:
            user.locale = payload.locale
        changed_fields.append("locale")

    session = getattr(uow, "session", None)
    if session is not None and hasattr(session, "flush"):
        await session.flush()

    audit = getattr(uow, "audit", None)
    if changed_fields and audit is not None and hasattr(audit, "record"):
        ip = request.client.host if request.client else None
        await audit.record(
            principal.user_id,
            "user.update_profile",
            principal.user_id,
            {"fields": changed_fields},
            ip,
        )
    return user_to_profile(user)
