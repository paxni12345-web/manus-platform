"""Admin user management router: GET/PATCH /v1/admin/users and read-only impersonation.

Callers: apps.api.main, operator dashboard, and admin users unit tests.
Constraints: Enforces require_admin; all mutations audited via AdminService; <= 300 LOC.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, get_pagination, get_uow, require_admin
from apps.api.services.admin_service import AdminService
from packages.contracts.api import Page, PageParams
from packages.db.models import UserModel

router = APIRouter(prefix="/v1/admin/users", tags=["admin-users"])


class AdminUserOut(BaseModel):
    """Admin view of a platform user."""

    id: str
    email: str
    name: str
    role: str
    plan_id: str
    is_active: bool
    created_at: datetime


class AdminUserPatchIn(BaseModel):
    """Partial update payload for admin user management."""

    role: str | None = Field(default=None, min_length=1, max_length=32)
    plan_id: str | None = Field(default=None, min_length=1, max_length=64)
    is_active: bool | None = None


class ImpersonateReadonlyIn(BaseModel):
    """Payload to start a read-only impersonation session."""

    reason: str = Field(min_length=3, max_length=500)
    ttl_minutes: int = Field(default=15, ge=1, le=60)


class ImpersonateReadonlyOut(BaseModel):
    """Read-only impersonation session response."""

    token: str
    target_user_id: str
    admin_id: str
    read_only: bool
    expires_at: datetime


def _to_user_out(row: Any) -> AdminUserOut:
    return AdminUserOut(
        id=str(row.id),
        email=str(row.email),
        name=str(row.name),
        role=str(getattr(row, "role", "user")),
        plan_id=str(getattr(row, "plan_id", "free")),
        is_active=bool(getattr(row, "is_active", True)),
        created_at=getattr(row, "created_at", None) or datetime.now(UTC),
    )


@router.get("", response_model=Page[AdminUserOut])
async def admin_list_users(
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
    page: Annotated[PageParams, Depends(get_pagination)],
    role: Annotated[str | None, Query()] = None,
    plan_id: Annotated[str | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
) -> Page[AdminUserOut]:
    """List platform users with optional role, plan, and active filters."""
    _ = admin
    if hasattr(uow.users, "admin_list"):
        res = await uow.users.admin_list(
            role=role,
            plan_id=plan_id,
            is_active=is_active,
            cursor=page.cursor,
            limit=page.limit,
        )
        return Page[AdminUserOut](
            items=[_to_user_out(u) for u in res.items],
            next_cursor=getattr(res, "next_cursor", None),
            has_more=bool(getattr(res, "has_more", False)),
        )

    criteria: list[Any] = []
    if role is not None:
        criteria.append(UserModel.role == role)
    if plan_id is not None:
        criteria.append(UserModel.plan_id == plan_id)
    if is_active is not None:
        criteria.append(UserModel.is_active.is_(is_active))
    kp = await uow.users.paginate(
        cursor=page.cursor,
        limit=page.limit,
        criteria=criteria,
        order_column=UserModel.created_at,
        id_column=UserModel.id,
        descending=True,
    )
    return Page[AdminUserOut](
        items=[_to_user_out(u) for u in kp.items],
        next_cursor=kp.next_cursor,
        has_more=kp.has_more,
    )


@router.patch("/{user_id}", response_model=AdminUserOut)
async def admin_patch_user(
    user_id: str,
    body: AdminUserPatchIn,
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
) -> AdminUserOut:
    """Update user role, plan, or active status with mandatory audit logging."""
    svc = AdminService()
    updated = await svc.update_user(
        uow,
        admin=admin,
        user_id=user_id,
        role=body.role,
        plan_id=body.plan_id,
        is_active=body.is_active,
    )
    return _to_user_out(updated)


@router.post("/{user_id}/impersonate-readonly", response_model=ImpersonateReadonlyOut)
async def admin_impersonate_readonly(
    user_id: str,
    body: ImpersonateReadonlyIn,
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
) -> ImpersonateReadonlyOut:
    """Create a read-only impersonation session for support with mandatory audit."""
    svc = AdminService()
    session = await svc.impersonate_readonly(
        uow,
        admin=admin,
        user_id=user_id,
        reason=body.reason,
        ttl_minutes=body.ttl_minutes,
    )
    return ImpersonateReadonlyOut(
        token=session.token,
        target_user_id=session.target_user_id,
        admin_id=session.admin_id,
        read_only=session.read_only,
        expires_at=session.expires_at,
    )


class UserReasonIn(BaseModel):
    """Reason payload for suspend or break-glass actions."""

    reason: str = Field(min_length=1, max_length=500)


@router.post("/{user_id}/suspend")
async def admin_suspend_user(
    user_id: str,
    body: UserReasonIn,
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, bool]:
    """Suspend a user account and record an audit entry."""
    svc = AdminService()
    await svc.update_user(uow, admin=admin, user_id=user_id, is_active=False)
    _ = body.reason
    return {"ok": True}


@router.post("/{user_id}/break-glass")
async def admin_break_glass_user(
    user_id: str,
    body: UserReasonIn,
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """Issue a time-boxed break-glass impersonation grant with audit trail."""
    svc = AdminService()
    session = await svc.impersonate_readonly(
        uow, admin=admin, user_id=user_id, reason=body.reason
    )
    return {
        "grant_id": session.token,
        "user_id": session.target_user_id,
        "expires_at": session.expires_at.isoformat(),
        "audit_id": session.token,
    }


__all__ = [
    "AdminUserOut",
    "AdminUserPatchIn",
    "ImpersonateReadonlyIn",
    "ImpersonateReadonlyOut",
    "admin_impersonate_readonly",
    "admin_list_users",
    "admin_patch_user",
    "router",
]
