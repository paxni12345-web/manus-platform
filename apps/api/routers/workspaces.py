"""FastAPI router for `/v1/orgs/{org_id}/workspaces` (list, create, delete).

Callers: apps.api.routers, web org UI, and unit tests.
Constraints: ADR-013 compliant; org-scoped workspaces.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(prefix="/v1/orgs/{org_id}/workspaces", tags=["workspaces"])


class WorkspaceCreateIn(BaseModel):
    """Payload to create a workspace inside an organization."""

    name: str = Field(min_length=1, max_length=100)


def _get_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "org_workspaces_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.org_workspaces_store = created
    return created


@router.get("")
def list_workspaces(
    org_id: str,
    _user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """List workspaces belonging to `org_id`."""
    return {"workspaces": [w for w in store.values() if w.get("org_id") == org_id]}


@router.post("")
def create_workspace(
    org_id: str,
    body: WorkspaceCreateIn,
    _user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """Create a new workspace inside `org_id`."""
    wid = f"ws-{len(store) + 1}"
    rec = {"id": wid, "org_id": org_id, "name": body.name}
    store[wid] = rec
    return rec


@router.delete("/{workspace_id}")
def delete_workspace(
    org_id: str,
    workspace_id: str,
    _user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, bool]:
    """Delete a workspace belonging to `org_id`."""
    rec = store.get(workspace_id)
    if rec is None or rec.get("org_id") != org_id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Workspace not found")
    del store[workspace_id]
    return {"deleted": True}


__all__ = ["WorkspaceCreateIn", "router"]
