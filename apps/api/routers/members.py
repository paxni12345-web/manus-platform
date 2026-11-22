"""FastAPI router for `/v1/orgs/{org_id}/members` (list, update role, remove).

Callers: apps.api.routers, web org members UI, and unit tests.
Constraints: ADR-013 compliant; uses Role from contracts.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Role

router = APIRouter(prefix="/v1/orgs/{org_id}/members", tags=["members"])


class MemberRoleUpdateIn(BaseModel):
    """Payload to update a member's Role."""

    role: Role


def _get_store(request: Request) -> dict[str, dict[str, dict[str, Any]]]:
    store = _state_attr(request, "org_members_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, dict[str, Any]]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.org_members_store = created
    return created


@router.get("")
def list_members(
    org_id: str,
    _user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, dict[str, Any]]], Depends(_get_store)],
) -> dict[str, Any]:
    """List members of `org_id`."""
    return {"members": list(store.get(org_id, {}).values())}


@router.patch("/{member_id}")
def update_member_role(
    org_id: str,
    member_id: str,
    body: MemberRoleUpdateIn,
    _user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, dict[str, Any]]], Depends(_get_store)],
) -> dict[str, Any]:
    """Update role of `member_id` in `org_id`."""
    members = store.get(org_id, {})
    if member_id not in members:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Member not found")
    members[member_id]["role"] = body.role.value
    return members[member_id]


@router.delete("/{member_id}")
def remove_member(
    org_id: str,
    member_id: str,
    _user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, dict[str, Any]]], Depends(_get_store)],
) -> dict[str, bool]:
    """Remove `member_id` from `org_id`."""
    members = store.get(org_id, {})
    if member_id not in members:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Member not found")
    del members[member_id]
    return {"removed": True}


__all__ = ["MemberRoleUpdateIn", "router"]
