"""FastAPI router for `/v1/orgs/{org_id}/policies` (get and optimistic-lock update).

Callers: apps.api.routers, web Org PolicyEditor, and unit tests.
Constraints: ADR-013 compliant; enforces optimistic version check (409 on conflict).
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(prefix="/v1/orgs/{org_id}/policies", tags=["policies"])


class OrgPolicyUpdateIn(BaseModel):
    """Payload to update an organization's policy with optimistic locking."""

    version: int = Field(ge=0)
    denied_tools: list[str] = Field(default_factory=list)
    allowed_domains: list[str] = Field(default_factory=list)
    allowed_connectors: list[str] = Field(default_factory=list)


def _get_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "org_policies_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.org_policies_store = created
    return created


@router.get("")
def get_policy(
    org_id: str,
    _user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """Fetch current OrgPolicy for `org_id`."""
    return store.get(
        org_id,
        {
            "org_id": org_id,
            "version": 0,
            "denied_tools": [],
            "allowed_domains": [],
            "allowed_connectors": [],
        },
    )


@router.put("")
def update_policy(
    org_id: str,
    body: OrgPolicyUpdateIn,
    _user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """Update OrgPolicy if `body.version` matches; raise 409 on conflict."""
    cur = store.get(org_id, {"version": 0})
    if int(cur["version"]) != body.version:
        raise AppError(
            ErrorCode.INVALID_TRANSITION,
            "OrgPolicy version conflict; reload and retry",
        )
    updated = {
        "org_id": org_id,
        "version": body.version + 1,
        "denied_tools": list(body.denied_tools),
        "allowed_domains": list(body.allowed_domains),
        "allowed_connectors": list(body.allowed_connectors),
    }
    store[org_id] = updated
    return updated


__all__ = ["OrgPolicyUpdateIn", "router"]
