"""FastAPI router for org session policies and IP allowlist with lockout recovery.

Callers: apps.api, web sessions/IP settings UI, and session_policies unit tests.
Constraints: Warns on self-lockout and provides a recovery route.
"""

from __future__ import annotations

import ipaddress
import secrets
from dataclasses import dataclass, field
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.enterprise import IpAllowlist, SessionPolicy
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(tags=["session_policies"])


@dataclass
class SessionPolicyState:
    """In-memory / app.state carrier for session policies, allowlists, and recovery."""

    session_policies: dict[str, SessionPolicy] = field(default_factory=dict)
    ip_allowlists: dict[str, IpAllowlist] = field(default_factory=dict)
    recovery_tokens: dict[str, str] = field(default_factory=dict)


class SessionPolicyIn(BaseModel):
    """Payload to update an organization's session policy."""

    max_age_minutes: int = Field(default=480, ge=5)
    idle_timeout_minutes: int = Field(default=60, ge=5)
    max_concurrent_devices: int = Field(default=5, ge=1)
    require_step_up_for_risky: bool = True


class IpAllowlistIn(BaseModel):
    """Payload to update an organization's CIDR allowlist."""

    cidrs: list[str] = Field(default_factory=list)
    trust_proxy_headers: bool = False
    recovery_bypass_enabled: bool = True


class IpRecoveryIn(BaseModel):
    """Payload to clear/disable an organization's IP allowlist via recovery token."""

    recovery_token: str = Field(min_length=8)


def _get_state(request: Request) -> SessionPolicyState:
    state = _state_attr(request, "session_policy_state")
    if isinstance(state, SessionPolicyState):
        return state
    created = SessionPolicyState()
    if getattr(request, "app", None) is not None:
        request.app.state.session_policy_state = created
    return created


def _require_admin(user: AuthenticatedUser) -> None:
    if user.role not in {"admin", "owner"}:
        raise AppError(
            ErrorCode.ORG_PERMISSION_DENIED,
            "Administrator role required to manage session policies.",
        )


def _ip_in_cidrs(ip_str: str, cidrs: list[str]) -> bool:
    if not cidrs:
        return True
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    for cidr in cidrs:
        try:
            if addr in ipaddress.ip_network(cidr, strict=False):
                return True
        except ValueError as exc:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, f"Invalid CIDR notation: {cidr}"
            ) from exc
    return False


@router.get("/v1/orgs/{org_id}/session-policy")
def get_session_policy(
    org_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[SessionPolicyState, Depends(_get_state)],
) -> dict[str, Any]:
    """Return organization session policy."""
    _require_admin(user)
    policy = state.session_policies.get(org_id) or SessionPolicy(org_id=org_id)
    return policy.model_dump(mode="json")


@router.put("/v1/orgs/{org_id}/session-policy")
def put_session_policy(
    org_id: str,
    body: SessionPolicyIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[SessionPolicyState, Depends(_get_state)],
) -> dict[str, Any]:
    """Update organization session policy."""
    _require_admin(user)
    policy = SessionPolicy(org_id=org_id, **body.model_dump())
    state.session_policies[org_id] = policy
    return policy.model_dump(mode="json")


@router.get("/v1/orgs/{org_id}/ip-allowlist")
def get_ip_allowlist(
    org_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[SessionPolicyState, Depends(_get_state)],
) -> dict[str, Any]:
    """Return organization IP allowlist."""
    _require_admin(user)
    allow = state.ip_allowlists.get(org_id) or IpAllowlist(org_id=org_id)
    return allow.model_dump(mode="json")


@router.put("/v1/orgs/{org_id}/ip-allowlist")
def put_ip_allowlist(
    org_id: str,
    body: IpAllowlistIn,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[SessionPolicyState, Depends(_get_state)],
) -> dict[str, Any]:
    """Update IP allowlist, warning on lockout and issuing a recovery token."""
    _require_admin(user)
    caller_ip = request.client.host if request.client else "127.0.0.1"
    self_locked_out = bool(body.cidrs) and not _ip_in_cidrs(caller_ip, body.cidrs)
    allow = IpAllowlist(org_id=org_id, **body.model_dump())
    state.ip_allowlists[org_id] = allow
    recovery_token = state.recovery_tokens.setdefault(org_id, secrets.token_urlsafe(24))
    warning = (
        f"Current IP {caller_ip} is outside the allowlist; "
        "save recovery token to avoid lockout."
        if self_locked_out
        else None
    )
    return {
        **allow.model_dump(mode="json"),
        "self_lockout_warning": warning,
        "recovery_token": recovery_token if self_locked_out else None,
    }


@router.post("/v1/orgs/{org_id}/ip-allowlist/recover")
def recover_ip_allowlist(
    org_id: str,
    body: IpRecoveryIn,
    state: Annotated[SessionPolicyState, Depends(_get_state)],
) -> dict[str, Any]:
    """Emergency recovery route to clear an organization's IP allowlist on lockout."""
    expected = state.recovery_tokens.get(org_id)
    if not expected or not secrets.compare_digest(body.recovery_token, expected):
        raise AppError(ErrorCode.AUTH_FORBIDDEN, "Invalid IP allowlist recovery token.")
    allow = state.ip_allowlists.get(org_id)
    if allow is not None and not allow.recovery_bypass_enabled:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "Recovery bypass is disabled for this organization.",
        )
    cleared = IpAllowlist(org_id=org_id, cidrs=[])
    state.ip_allowlists[org_id] = cleared
    return {"org_id": org_id, "recovered": True, "cidrs": []}


__all__ = [
    "IpAllowlistIn",
    "IpRecoveryIn",
    "SessionPolicyIn",
    "SessionPolicyState",
    "router",
]
