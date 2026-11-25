"""FastAPI router for SCIM 2.0 `/scim/v2/Users` and `/scim/v2/Groups`.

Callers: External IdPs (Okta/Azure AD/Google), apps.api.routers, unit tests.
Constraints: <= 300 LOC; bearer token hashing; isolated from agent_core/tools.
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass, field
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request
from pydantic import BaseModel, Field

from apps.api.deps import _state_attr, extract_bearer_token
from packages.contracts.errors import AppError, ErrorCode
from packages.orgs.sso.scim import ScimService

router = APIRouter(prefix="/scim/v2", tags=["scim"])


@dataclass
class ScimTokenRecord:
    """Stored hashed SCIM bearer token bound to an organization."""

    token_id: str
    org_id: str
    token_hash: str
    revoked_at: datetime | None = None


@dataclass
class ScimState:
    """In-memory / app.state carrier for SCIM tokens and provisioning service."""

    tokens: dict[str, ScimTokenRecord] = field(default_factory=dict)
    service: ScimService = field(default_factory=ScimService)


class ScimUserCreateIn(BaseModel):
    """SCIM 2.0 User creation payload."""

    userName: str = Field(min_length=3)
    displayName: str = ""
    active: bool = True
    emails: list[dict[str, Any]] = Field(default_factory=list)


class ScimPatchIn(BaseModel):
    """SCIM 2.0 PatchOp payload."""

    Operations: list[dict[str, Any]] = Field(default_factory=list)


class ScimGroupCreateIn(BaseModel):
    """SCIM 2.0 Group creation payload."""

    displayName: str = Field(min_length=1)
    members: list[dict[str, Any]] = Field(default_factory=list)


def hash_scim_token(raw_token: str) -> str:
    """Hash a raw SCIM bearer token using SHA-256."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _get_scim_state(request: Request) -> ScimState:
    state = _state_attr(request, "scim_state")
    if isinstance(state, ScimState):
        return state
    created = ScimState()
    if getattr(request, "app", None) is not None:
        request.app.state.scim_state = created
    return created


def require_scim_org(
    authorization: Annotated[str | None, Header()] = None,
    state: Annotated[ScimState, Depends(_get_scim_state)] = ...,  # type: ignore[assignment]
) -> str:
    """Authenticate SCIM bearer token using hash comparison and return org_id."""
    raw_token = extract_bearer_token(authorization)
    if raw_token is None:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "SCIM bearer token required.")
    candidate_hash = hash_scim_token(raw_token)
    for rec in state.tokens.values():
        if rec.revoked_at is not None:
            continue
        if hmac.compare_digest(candidate_hash, rec.token_hash):
            return rec.org_id
    raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid or revoked SCIM token.")


@router.get("/Users")
def list_scim_users(
    org_id: Annotated[str, Depends(require_scim_org)],
    state: Annotated[ScimState, Depends(_get_scim_state)],
    filter_expr: Annotated[str | None, Query(alias="filter")] = None,
) -> dict[str, Any]:
    """List SCIM users for the authenticated organization."""
    users = state.service.list_users(org_id, filter_expr=filter_expr)
    return {
        "schemas": ["urn:ietf:params:scim:api:messages:2.0:ListResponse"],
        "totalResults": len(users),
        "Resources": [u.model_dump() for u in users],
    }


@router.post("/Users", status_code=201)
def create_scim_user(
    body: ScimUserCreateIn,
    org_id: Annotated[str, Depends(require_scim_org)],
    state: Annotated[ScimState, Depends(_get_scim_state)],
) -> dict[str, Any]:
    """Create a SCIM user in the authenticated organization."""
    user = state.service.create_user(
        org_id,
        user_name=body.userName,
        display_name=body.displayName,
        active=body.active,
        emails=body.emails or None,
    )
    return user.model_dump()


@router.get("/Users/{user_id}")
def get_scim_user(
    user_id: str,
    org_id: Annotated[str, Depends(require_scim_org)],
    state: Annotated[ScimState, Depends(_get_scim_state)],
) -> dict[str, Any]:
    """Fetch a single SCIM user by ID."""
    return state.service.get_user(org_id, user_id).model_dump()


@router.patch("/Users/{user_id}")
def patch_scim_user(
    user_id: str,
    body: ScimPatchIn,
    org_id: Annotated[str, Depends(require_scim_org)],
    state: Annotated[ScimState, Depends(_get_scim_state)],
) -> dict[str, Any]:
    """Patch a SCIM user; deactivating revokes all active sessions and tokens."""
    return state.service.patch_user(org_id, user_id, body.Operations).model_dump()


@router.get("/Groups")
def list_scim_groups(
    org_id: Annotated[str, Depends(require_scim_org)],
    state: Annotated[ScimState, Depends(_get_scim_state)],
    filter_expr: Annotated[str | None, Query(alias="filter")] = None,
) -> dict[str, Any]:
    """List SCIM groups for the authenticated organization."""
    groups = state.service.list_groups(org_id, filter_expr=filter_expr)
    return {
        "schemas": ["urn:ietf:params:scim:api:messages:2.0:ListResponse"],
        "totalResults": len(groups),
        "Resources": [g.model_dump() for g in groups],
    }


@router.post("/Groups", status_code=201)
def create_scim_group(
    body: ScimGroupCreateIn,
    org_id: Annotated[str, Depends(require_scim_org)],
    state: Annotated[ScimState, Depends(_get_scim_state)],
) -> dict[str, Any]:
    """Create a SCIM group in the authenticated organization."""
    member_ids = [
        str(m["value"]) for m in body.members if isinstance(m, dict) and "value" in m
    ]
    grp = state.service.create_group(
        org_id, display_name=body.displayName, members=member_ids
    )
    return grp.model_dump()


@router.patch("/Groups/{group_id}")
def patch_scim_group(
    group_id: str,
    body: ScimPatchIn,
    org_id: Annotated[str, Depends(require_scim_org)],
    state: Annotated[ScimState, Depends(_get_scim_state)],
) -> dict[str, Any]:
    """Patch a SCIM group's displayName or membership."""
    return state.service.patch_group(org_id, group_id, body.Operations).model_dump()


__all__ = [
    "ScimGroupCreateIn",
    "ScimPatchIn",
    "ScimState",
    "ScimTokenRecord",
    "ScimUserCreateIn",
    "hash_scim_token",
    "require_scim_org",
    "router",
]
