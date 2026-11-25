"""Admin feature flags router: GET/PUT /v1/admin/flags.

Callers: apps.api.main, operator dashboard, and admin flags unit tests.
Constraints: Enforces require_admin; invalidates shared FeatureFlagService; <= 300 LOC.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_uow, require_admin
from apps.api.services.admin_service import AdminService
from packages.platform.feature_flags.service import FeatureFlagService
from packages.platform.feature_flags.store import FeatureFlagStore

router = APIRouter(prefix="/v1/admin/flags", tags=["admin-flags"])


class FeatureFlagOut(BaseModel):
    """Serialized feature flag state and targeting rules."""

    key: str
    enabled: bool
    rules: dict[str, Any] = Field(default_factory=dict)


class FeatureFlagPutIn(BaseModel):
    """Payload to create or update a runtime feature flag."""

    enabled: bool
    rules: dict[str, Any] = Field(default_factory=dict)


def _get_flag_service(request: Request) -> tuple[FeatureFlagService, FeatureFlagStore]:
    svc = _state_attr(request, "feature_flags")
    store = _state_attr(request, "feature_flag_store")
    if isinstance(svc, FeatureFlagService):
        if isinstance(store, FeatureFlagStore):
            return svc, store
        return svc, svc._store
    created_store = store if isinstance(store, FeatureFlagStore) else FeatureFlagStore()
    created_svc = FeatureFlagService(created_store)
    if getattr(request, "app", None) is not None:
        request.app.state.feature_flag_store = created_store
        request.app.state.feature_flags = created_svc
    return created_svc, created_store


@router.get("", response_model=list[FeatureFlagOut])
async def admin_list_flags(
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    request: Request,
) -> list[FeatureFlagOut]:
    """List all runtime feature flags with env overrides applied."""
    _ = admin
    _, store = _get_flag_service(request)
    records = await store.list_all()
    return [
        FeatureFlagOut(key=rec.key, enabled=rec.enabled, rules=dict(rec.rules))
        for rec in records
    ]


@router.put("/{key}", response_model=FeatureFlagOut)
async def admin_put_flag(
    key: str,
    body: FeatureFlagPutIn,
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    request: Request,
    uow: Annotated[Any, Depends(get_uow)],
) -> FeatureFlagOut:
    """Update a feature flag, invalidate cache for workers, and audit."""
    flag_svc, _ = _get_flag_service(request)
    admin_svc = AdminService()
    rec = await admin_svc.set_feature_flag(
        uow,
        admin=admin,
        flag_service=flag_svc,
        key=key,
        enabled=body.enabled,
        rules=body.rules,
    )
    return FeatureFlagOut(key=rec.key, enabled=rec.enabled, rules=dict(rec.rules))


__all__ = [
    "FeatureFlagOut",
    "FeatureFlagPutIn",
    "admin_list_flags",
    "admin_put_flag",
    "router",
]
