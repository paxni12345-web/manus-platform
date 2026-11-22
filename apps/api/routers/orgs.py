"""FastAPI router for `/v1/orgs` (create, list, get organization).

Callers: apps.api.routers, web org UI, and unit tests.
Constraints: ADR-013 compliant; delegates to in-memory/state store cleanly.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(prefix="/v1/orgs", tags=["orgs"])


class OrgCreateIn(BaseModel):
    """Payload to create an organization."""

    name: str = Field(min_length=2, max_length=100)
    slug: str = Field(min_length=2, max_length=64, pattern="^[a-z0-9-]+$")


def _get_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "orgs_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.orgs_store = created
    return created


@router.get("")
def list_orgs(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """List organizations owned by or accessible to `user`."""
    return {"orgs": [o for o in store.values() if o.get("owner_id") == user.id]}


@router.post("")
def create_org(
    body: OrgCreateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """Create a new organization owned by `user`."""
    if body.slug in store:
        raise AppError(ErrorCode.INVALID_TRANSITION, "Organization slug already exists")
    rec = {"id": f"org-{len(store) + 1}", "owner_id": user.id, **body.model_dump()}
    store[body.slug] = rec
    return rec


@router.get("/{slug}")
def get_org(
    slug: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """Get organization details by slug."""
    rec = store.get(slug)
    if rec is None or rec.get("owner_id") != user.id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Organization not found")
    return rec


__all__ = ["OrgCreateIn", "router"]
