"""Admin moderation router: GET /v1/admin/moderation/queue, POST /{id}/decision.

Callers: apps.api.main, trust & safety dashboard, and moderation unit tests.
Constraints: Enforces require_admin; decisions audited via AdminService; <= 300 LOC.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_uow, require_admin
from apps.api.services.admin_service import AdminService

router = APIRouter(prefix="/v1/admin/moderation", tags=["admin-moderation"])


class ModerationItemOut(BaseModel):
    """Moderation queue item representation."""

    id: str
    target_type: str
    target_id: str
    reason: str
    status: str = "pending"
    decided_by: str | None = None
    decided_at: str | None = None


class ModerationDecisionIn(BaseModel):
    """Moderation decision payload."""

    decision: Literal["approved", "rejected", "escalated"]
    reason: str = Field(default="", max_length=500)


def _get_queue(request: Request) -> dict[str, dict[str, Any]]:
    queue = _state_attr(request, "moderation_queue")
    if isinstance(queue, dict):
        return queue
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.moderation_queue = created
    return created


def _to_item_out(raw: dict[str, Any]) -> ModerationItemOut:
    return ModerationItemOut(
        id=str(raw["id"]),
        target_type=str(raw.get("target_type", "task")),
        target_id=str(raw.get("target_id", "")),
        reason=str(raw.get("reason", "")),
        status=str(raw.get("status", "pending")),
        decided_by=raw.get("decided_by"),
        decided_at=raw.get("decided_at"),
    )


@router.get("")
async def admin_list_moderation_wrapped(
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    request: Request,
    status: Annotated[str | None, Query()] = None,
) -> dict[str, list[ModerationItemOut]]:
    """List moderation queue items wrapped in `{items}` for Admin UI."""
    items = await admin_list_moderation_queue(
        admin=admin, request=request, status=status
    )
    return {"items": items}


@router.get("/queue", response_model=list[ModerationItemOut])
async def admin_list_moderation_queue(
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    request: Request,
    status: Annotated[str | None, Query()] = None,
) -> list[ModerationItemOut]:
    """List moderation queue items optionally filtered by status."""
    _ = admin
    queue = _get_queue(request)
    items = list(queue.values())
    if status is not None:
        items = [it for it in items if str(it.get("status", "pending")) == status]
    return [_to_item_out(it) for it in items]


@router.post("/{item_id}/decision", response_model=ModerationItemOut)
async def admin_moderation_decision(
    item_id: str,
    body: ModerationDecisionIn,
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    request: Request,
    uow: Annotated[Any, Depends(get_uow)],
) -> ModerationItemOut:
    """Apply a moderation decision and record an audit log entry."""
    queue = _get_queue(request)
    svc = AdminService()
    updated = await svc.decide_moderation(
        uow,
        admin=admin,
        queue=queue,
        item_id=item_id,
        decision=body.decision,
        reason=body.reason,
    )
    return _to_item_out(updated)


@router.post("/{item_id}/decide")
async def admin_moderation_decide_alias(
    item_id: str,
    body: ModerationDecisionIn,
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    request: Request,
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """Apply a moderation decision for Admin UI."""
    out = await admin_moderation_decision(
        item_id=item_id, body=body, admin=admin, request=request, uow=uow
    )
    return {"ok": True, "audit_id": f"mod-{out.id}"}


__all__ = [
    "ModerationDecisionIn",
    "ModerationItemOut",
    "admin_list_moderation_queue",
    "admin_moderation_decision",
    "router",
]
