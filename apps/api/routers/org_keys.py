"""FastAPI router for BYOK key configuration, rotation, and multi-approver revocation.

Callers: apps.api, web BYOK settings UI, and org_keys unit tests.
Constraints: Requires step-up verification header; revocation requires multi-approver.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.common import new_ulid, utc_now
from packages.contracts.enterprise import ApprovalRequest, KeyConfig
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(tags=["org_keys"])


@dataclass
class OrgKeysState:
    """In-memory / app.state carrier for BYOK key configs and multi-approvals."""

    keys: dict[str, KeyConfig] = field(default_factory=dict)
    approvals: dict[str, ApprovalRequest] = field(default_factory=dict)


class KeyConfigIn(BaseModel):
    """Payload to configure or rotate an organization's BYOK key."""

    provider: Literal["aws_kms", "gcp_kms", "azure_kv", "vault_transit", "hsm_pkcs11"]
    key_ref: str = Field(min_length=3, max_length=512)


class KeyRevokeIn(BaseModel):
    """Payload to request or execute BYOK key revocation."""

    approval_request_id: str | None = None
    required_approvals: int = Field(default=2, ge=2, le=5)


def _get_state(request: Request) -> OrgKeysState:
    state = _state_attr(request, "org_keys_state")
    if isinstance(state, OrgKeysState):
        return state
    created = OrgKeysState()
    if getattr(request, "app", None) is not None:
        request.app.state.org_keys_state = created
    return created


def _require_admin_and_step_up(
    user: AuthenticatedUser, step_up_token: str | None
) -> None:
    if user.role not in {"admin", "owner"}:
        raise AppError(
            ErrorCode.ORG_PERMISSION_DENIED,
            "Administrator role required to manage organization keys.",
        )
    if not (step_up_token and step_up_token.strip()):
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "Step-up authentication (X-Step-Up-Token) is required for key operations.",
        )


@router.get("/v1/orgs/{org_id}/keys")
def get_org_key(
    org_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[OrgKeysState, Depends(_get_state)],
) -> dict[str, Any]:
    """Return current BYOK key metadata for `org_id`."""
    if user.role not in {"admin", "owner"}:
        raise AppError(ErrorCode.ORG_PERMISSION_DENIED, "Admin role required.")
    cfg = state.keys.get(org_id)
    if cfg is None:
        return {"org_id": org_id, "configured": False}
    return {"configured": True, **cfg.model_dump(mode="json")}


@router.put("/v1/orgs/{org_id}/keys")
def put_org_key(
    org_id: str,
    body: KeyConfigIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[OrgKeysState, Depends(_get_state)],
    x_step_up_token: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Set or replace BYOK key reference (requires step-up)."""
    _require_admin_and_step_up(user, x_step_up_token)
    cfg = KeyConfig(
        org_id=org_id, provider=body.provider, key_ref=body.key_ref, state="active"
    )
    state.keys[org_id] = cfg
    return cfg.model_dump(mode="json")


@router.post("/v1/orgs/{org_id}/keys/rotate")
def rotate_org_key(
    org_id: str,
    body: KeyConfigIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[OrgKeysState, Depends(_get_state)],
    x_step_up_token: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Rotate organization BYOK key (requires step-up)."""
    _require_admin_and_step_up(user, x_step_up_token)
    cfg = KeyConfig(
        org_id=org_id,
        provider=body.provider,
        key_ref=body.key_ref,
        state="active",
        rotated_at=utc_now(),
    )
    state.keys[org_id] = cfg
    return cfg.model_dump(mode="json")


@router.post("/v1/orgs/{org_id}/keys/revoke")
def revoke_org_key(
    org_id: str,
    body: KeyRevokeIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[OrgKeysState, Depends(_get_state)],
    x_step_up_token: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Initiate or finalize crypto-shred key revocation (step-up + multi-approver)."""
    _require_admin_and_step_up(user, x_step_up_token)
    cfg = state.keys.get(org_id)
    if cfg is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "No BYOK key configured for org.")

    if body.approval_request_id is None:
        req = ApprovalRequest(
            request_id=new_ulid(),
            org_id=org_id,
            action="revoke_key",
            requested_by=user.id,
            required_approvals=body.required_approvals,
            approvers=[],
            state="pending",
        )
        state.approvals[req.request_id] = req
        state.keys[org_id] = cfg.model_copy(update={"state": "pending_revoke"})
        return {
            "status": "pending_approval",
            "approval_request": req.model_dump(mode="json"),
        }

    existing = state.approvals.get(body.approval_request_id)
    if existing is None or existing.org_id != org_id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Approval request not found.")
    if (
        len(existing.approvers) < existing.required_approvals
        or existing.state != "approved"
    ):
        raise AppError(
            ErrorCode.ORG_PERMISSION_DENIED,
            "Multi-approver quorum has not been reached for key revocation.",
        )
    revoked = cfg.model_copy(update={"state": "revoked", "revoked_at": utc_now()})
    state.keys[org_id] = revoked
    return {"status": "revoked", "key": revoked.model_dump(mode="json")}


@router.post("/v1/orgs/{org_id}/keys/approvals/{request_id}/approve")
def approve_key_revoke(
    org_id: str,
    request_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[OrgKeysState, Depends(_get_state)],
    x_step_up_token: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Add an independent admin approval; requester cannot self-approve."""
    _require_admin_and_step_up(user, x_step_up_token)
    req = state.approvals.get(request_id)
    if req is None or req.org_id != org_id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Approval request not found.")
    if req.requested_by == user.id:
        raise AppError(
            ErrorCode.ORG_PERMISSION_DENIED,
            "Requester cannot approve their own key revocation request.",
        )
    approvers = req.approvers if user.id in req.approvers else [*req.approvers, user.id]
    new_state: Literal["pending", "approved"] = (
        "approved" if len(approvers) >= req.required_approvals else "pending"
    )
    updated = req.model_copy(update={"approvers": approvers, "state": new_state})
    state.approvals[request_id] = updated
    return updated.model_dump(mode="json")


__all__ = ["KeyConfigIn", "KeyRevokeIn", "OrgKeysState", "router"]
