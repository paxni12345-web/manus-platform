"""Admin organization management router: GET/PATCH /v1/admin/orgs.

Callers: apps.api.main, operator dashboard, and admin orgs unit tests.
Constraints: Enforces require_admin; mutations audited via AdminService; <= 300 LOC.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import (
    AuthenticatedUser,
    _state_attr,
    get_pagination,
    get_uow,
    require_admin,
)
from apps.api.services.admin_service import AdminService
from packages.contracts.api import Page, PageParams
from packages.db.models import OrganizationModel

router = APIRouter(prefix="/v1/admin/orgs", tags=["admin-orgs"])


class AdminOrgOut(BaseModel):
    """Admin view of an organization."""

    id: str
    name: str
    slug: str
    plan_id: str
    sso_enforced: bool
    created_at: datetime


class AdminOrgPatchIn(BaseModel):
    """Partial update payload for admin organization management."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    plan_id: str | None = Field(default=None, min_length=1, max_length=64)
    sso_enforced: bool | None = None


def _to_org_out(row: Any) -> AdminOrgOut:
    if isinstance(row, dict):
        return AdminOrgOut(
            id=str(row["id"]),
            name=str(row["name"]),
            slug=str(row["slug"]),
            plan_id=str(row.get("plan_id", "free")),
            sso_enforced=bool(row.get("sso_enforced", False)),
            created_at=row.get("created_at") or datetime.now(UTC),
        )
    return AdminOrgOut(
        id=str(row.id),
        name=str(row.name),
        slug=str(row.slug),
        plan_id=str(getattr(row, "plan_id", "free")),
        sso_enforced=bool(getattr(row, "sso_enforced", False)),
        created_at=getattr(row, "created_at", None) or datetime.now(UTC),
    )


@router.get("", response_model=Page[AdminOrgOut])
async def admin_list_orgs(
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    request: Request,
    uow: Annotated[Any, Depends(get_uow)],
    page: Annotated[PageParams, Depends(get_pagination)],
) -> Page[AdminOrgOut]:
    """List all organizations across tenants."""
    _ = admin
    if hasattr(uow, "orgs"):
        if hasattr(uow.orgs, "admin_list"):
            res = await uow.orgs.admin_list(cursor=page.cursor, limit=page.limit)
            return Page[AdminOrgOut](
                items=[_to_org_out(o) for o in res.items],
                next_cursor=getattr(res, "next_cursor", None),
                has_more=bool(getattr(res, "has_more", False)),
            )
        kp = await uow.orgs.paginate(
            cursor=page.cursor,
            limit=page.limit,
            criteria=[],
            order_column=OrganizationModel.created_at,
            id_column=OrganizationModel.id,
            descending=True,
        )
        return Page[AdminOrgOut](
            items=[_to_org_out(o) for o in kp.items],
            next_cursor=kp.next_cursor,
            has_more=kp.has_more,
        )

    store = _state_attr(request, "orgs_store")
    rows = list(store.values()) if isinstance(store, dict) else []
    return Page[AdminOrgOut](
        items=[_to_org_out(o) for o in rows[: page.limit]],
        next_cursor=None,
        has_more=len(rows) > page.limit,
    )


@router.patch("/{org_id}", response_model=AdminOrgOut)
async def admin_patch_org(
    org_id: str,
    body: AdminOrgPatchIn,
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    request: Request,
    uow: Annotated[Any, Depends(get_uow)],
) -> AdminOrgOut:
    """Update organization plan, name, or SSO enforcement with mandatory audit."""
    svc = AdminService()
    store = _state_attr(request, "orgs_store")
    updated = await svc.update_org(
        uow,
        admin=admin,
        org_id=org_id,
        name=body.name,
        plan_id=body.plan_id,
        sso_enforced=body.sso_enforced,
        orgs_store=store if isinstance(store, dict) else None,
    )
    return _to_org_out(updated)


__all__ = [
    "AdminOrgOut",
    "AdminOrgPatchIn",
    "admin_list_orgs",
    "admin_patch_org",
    "router",
]
