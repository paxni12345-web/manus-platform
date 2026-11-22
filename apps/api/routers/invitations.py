"""FastAPI router for `/v1/orgs/{org_id}/invitations` (create, list, accept, revoke).

Callers: apps.api.routers, web org invite dialog, and unit tests.
Constraints: ADR-013 compliant; stores hashed token only.
"""

from __future__ import annotations

import hashlib
import secrets
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Role

router = APIRouter(prefix="/v1/orgs/{org_id}/invitations", tags=["invitations"])


class InviteCreateIn(BaseModel):
    """Payload to invite a user by email to an organization."""

    email: EmailStr
    role: Role = Role.member


def _get_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "org_invites_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.org_invites_store = created
    return created


@router.get("")
def list_invitations(
    org_id: str,
    _user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """List pending invitations for `org_id`."""
    return {"invitations": [v for v in store.values() if v.get("org_id") == org_id]}


@router.post("")
def create_invitation(
    org_id: str,
    body: InviteCreateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """Create an organization invitation and return raw token once."""
    token = f"inv_{secrets.token_urlsafe(24)}"
    th = hashlib.sha256(token.encode("utf-8")).hexdigest()
    iid = f"inv-{len(store) + 1}"
    rec = {
        "id": iid,
        "org_id": org_id,
        "email": str(body.email),
        "role": body.role.value,
        "token_hash": th,
        "invited_by": user.id,
        "status": "pending",
    }
    store[iid] = rec
    return {**rec, "token": token}


@router.delete("/{invite_id}")
def revoke_invitation(
    org_id: str,
    invite_id: str,
    _user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, bool]:
    """Revoke a pending invitation."""
    rec = store.get(invite_id)
    if rec is None or rec.get("org_id") != org_id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Invitation not found")
    del store[invite_id]
    return {"revoked": True}


__all__ = ["InviteCreateIn", "router"]
