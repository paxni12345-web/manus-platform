"""Admin sandbox management router: list, terminate, and warm pool status.

Callers: apps.api.main, operator dashboard, and admin unit tests.
Constraints: Enforces require_admin; terminate audited via AdminService; <= 300 LOC.
"""

from __future__ import annotations

from collections import Counter
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, get_uow, require_admin
from apps.api.routers.admin import sandbox_to_info
from apps.api.services.admin_service import AdminService
from packages.contracts.sandbox import SandboxInfo, SandboxStatus
from packages.db.models import SandboxModel

router = APIRouter(prefix="/v1/admin/sandboxes", tags=["admin-sandboxes"])


class SandboxPoolOut(BaseModel):
    """Warm-pool and active sandbox capacity summary."""

    total: int
    by_status: dict[str, int] = Field(default_factory=dict)
    by_provider: dict[str, int] = Field(default_factory=dict)


class TerminateSandboxIn(BaseModel):
    """Optional termination reason."""

    reason: str = Field(default="admin_terminate", max_length=500)


@router.get("", response_model=list[SandboxInfo])
async def admin_list_sandboxes(
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
    status: Annotated[SandboxStatus | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[SandboxInfo]:
    """List active, warm-pool, or stopped sandboxes."""
    _ = admin
    if hasattr(uow.sandboxes, "admin_list_sandboxes"):
        rows = await uow.sandboxes.admin_list_sandboxes(status=status, limit=limit)
    else:
        criteria = [SandboxModel.status == status.value] if status is not None else []
        rows = await uow.sandboxes.list(*criteria, limit=limit)
    return [sandbox_to_info(r) for r in rows]


@router.post("/{sandbox_id}/terminate", response_model=SandboxInfo)
async def admin_terminate_sandbox(
    sandbox_id: str,
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
    body: TerminateSandboxIn | None = None,
) -> SandboxInfo:
    """Force-stop a sandbox instance and record an audit log entry."""
    svc = AdminService()
    reason = body.reason if body is not None else "admin_terminate"
    sbx = await svc.terminate_sandbox(
        uow, admin=admin, sandbox_id=sandbox_id, reason=reason
    )
    return sandbox_to_info(sbx)


@router.get("/pool", response_model=SandboxPoolOut)
async def admin_sandbox_pool(
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
) -> SandboxPoolOut:
    """Return warm-pool and active sandbox counts grouped by status and provider."""
    _ = admin
    if hasattr(uow.sandboxes, "admin_list_sandboxes"):
        rows = await uow.sandboxes.admin_list_sandboxes(status=None, limit=500)
    else:
        rows = await uow.sandboxes.list(limit=500)
    status_counts = Counter(str(getattr(r, "status", "unknown")) for r in rows)
    provider_counts = Counter(str(getattr(r, "provider", "docker")) for r in rows)
    return SandboxPoolOut(
        total=len(rows),
        by_status=dict(status_counts),
        by_provider=dict(provider_counts),
    )


__all__ = [
    "SandboxPoolOut",
    "TerminateSandboxIn",
    "admin_list_sandboxes",
    "admin_sandbox_pool",
    "admin_terminate_sandbox",
    "router",
]
