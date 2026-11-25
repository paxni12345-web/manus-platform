"""FastAPI router for legal holds, eDiscovery search, and evidence bundle export.

Callers: apps.api, admin legal UI, and legal_holds unit tests.
Constraints: Legal role only; every call appends an immutable audit log entry.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.common import new_ulid, utc_now
from packages.contracts.enterprise import LegalHold
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(tags=["legal_holds"])
_ALLOWED_ROLES = frozenset({"legal", "legal_counsel", "admin"})


@dataclass
class LegalHoldState:
    """In-memory / app.state carrier for legal holds and audit records."""

    holds: dict[str, LegalHold] = field(default_factory=dict)
    audit_log: list[dict[str, Any]] = field(default_factory=list)
    corpus: list[dict[str, Any]] = field(default_factory=list)


class LegalHoldCreateIn(BaseModel):
    """Payload to create an organization legal hold."""

    reason: str = Field(min_length=5, max_length=500)
    user_ids: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)


class EdiscoverySearchIn(BaseModel):
    """Payload to search organization records for eDiscovery."""

    query: str = Field(min_length=1, max_length=256)
    user_ids: list[str] = Field(default_factory=list)


def _get_state(request: Request) -> LegalHoldState:
    state = _state_attr(request, "legal_hold_state")
    if isinstance(state, LegalHoldState):
        return state
    created = LegalHoldState()
    if getattr(request, "app", None) is not None:
        request.app.state.legal_hold_state = created
    return created


def _require_legal_role(user: AuthenticatedUser) -> None:
    if user.role not in _ALLOWED_ROLES:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "Legal role privileges required for legal hold operations.",
        )


def _record_audit(
    state: LegalHoldState, user: AuthenticatedUser, action: str, target: str
) -> None:
    state.audit_log.append(
        {
            "id": new_ulid(),
            "actor_id": user.id,
            "action": action,
            "target": target,
            "created_at": utc_now().isoformat(),
        }
    )


@router.get("/v1/orgs/{org_id}/legal-holds")
def list_legal_holds(
    org_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[LegalHoldState, Depends(_get_state)],
) -> dict[str, Any]:
    """List legal holds for `org_id` and record audit trail."""
    _require_legal_role(user)
    _record_audit(state, user, "legal_hold.list", org_id)
    items = [
        h.model_dump(mode="json") for h in state.holds.values() if h.org_id == org_id
    ]
    return {"org_id": org_id, "items": items}


@router.post("/v1/orgs/{org_id}/legal-holds")
def create_legal_hold(
    org_id: str,
    body: LegalHoldCreateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[LegalHoldState, Depends(_get_state)],
) -> dict[str, Any]:
    """Create a new active legal hold for `org_id`."""
    _require_legal_role(user)
    hold = LegalHold(
        hold_id=new_ulid(),
        org_id=org_id,
        reason=body.reason,
        created_by=user.id,
        user_ids=body.user_ids,
        keywords=body.keywords,
        start_at=utc_now(),
        active=True,
    )
    state.holds[hold.hold_id] = hold
    _record_audit(state, user, "legal_hold.create", f"{org_id}:{hold.hold_id}")
    return hold.model_dump(mode="json")


@router.post("/v1/orgs/{org_id}/legal-holds/{hold_id}/release")
def release_legal_hold(
    org_id: str,
    hold_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[LegalHoldState, Depends(_get_state)],
) -> dict[str, Any]:
    """Release an active legal hold in `org_id`."""
    _require_legal_role(user)
    hold = state.holds.get(hold_id)
    if hold is None or hold.org_id != org_id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, f"Legal hold '{hold_id}' not found.")
    released = hold.model_copy(update={"active": False, "released_at": utc_now()})
    state.holds[hold_id] = released
    _record_audit(state, user, "legal_hold.release", f"{org_id}:{hold_id}")
    return released.model_dump(mode="json")


@router.post("/v1/orgs/{org_id}/ediscovery/search")
def ediscovery_search(
    org_id: str,
    body: EdiscoverySearchIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[LegalHoldState, Depends(_get_state)],
) -> dict[str, Any]:
    """Search org corpus matching query/users for eDiscovery."""
    _require_legal_role(user)
    _record_audit(state, user, "ediscovery.search", f"{org_id}:{body.query}")
    q = body.query.lower()
    matches = [
        item
        for item in state.corpus
        if item.get("org_id") == org_id
        and q in str(item.get("text", "")).lower()
        and (not body.user_ids or item.get("user_id") in body.user_ids)
    ]
    return {"org_id": org_id, "count": len(matches), "items": matches}


@router.post("/v1/orgs/{org_id}/legal-holds/{hold_id}/export")
def export_legal_hold_bundle(
    org_id: str,
    hold_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[LegalHoldState, Depends(_get_state)],
) -> dict[str, Any]:
    """Export eDiscovery evidence bundle for `hold_id`."""
    _require_legal_role(user)
    hold = state.holds.get(hold_id)
    if hold is None or hold.org_id != org_id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, f"Legal hold '{hold_id}' not found.")
    _record_audit(state, user, "legal_hold.export", f"{org_id}:{hold_id}")
    return {
        "org_id": org_id,
        "hold_id": hold_id,
        "exported_at": utc_now().isoformat(),
        "artifact_key": f"legal-exports/{org_id}/{hold_id}.zip",
    }


__all__ = ["EdiscoverySearchIn", "LegalHoldCreateIn", "LegalHoldState", "router"]
