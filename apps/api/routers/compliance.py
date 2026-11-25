"""FastAPI router for compliance controls, evidence, and temporary auditor links.

Callers: apps.api, web compliance UI, and compliance unit tests.
Constraints: Auditor links expire strictly after expires_at.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.common import utc_now
from packages.contracts.enterprise import ComplianceControl, EvidenceRecord
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(tags=["compliance"])


@dataclass
class AuditorLink:
    """Time-bounded read-only compliance portal link."""

    token: str
    org_id: str
    created_by: str
    expires_at: datetime


@dataclass
class ComplianceState:
    """In-memory / app.state carrier for controls, evidence, and auditor links."""

    controls: list[ComplianceControl] = field(
        default_factory=lambda: [
            ComplianceControl(
                id="mfa_enforced",
                framework="SOC2",
                title="MFA enforced for all users",
                collector_ref="packages.enterprise.compliance.controls.mfa_enforced",
            ),
            ComplianceControl(
                id="sso_enforced",
                framework="SOC2",
                title="SSO enforced for organization",
                collector_ref="packages.enterprise.compliance.controls.sso_enforced",
            ),
        ]
    )
    evidence: dict[str, list[EvidenceRecord]] = field(default_factory=dict)
    auditor_links: dict[str, AuditorLink] = field(default_factory=dict)


class AuditorLinkIn(BaseModel):
    """Payload to issue a temporary external auditor link."""

    ttl_hours: int = Field(default=72, ge=1, le=720)


def _get_state(request: Request) -> ComplianceState:
    state = _state_attr(request, "compliance_state")
    if isinstance(state, ComplianceState):
        return state
    created = ComplianceState()
    if getattr(request, "app", None) is not None:
        request.app.state.compliance_state = created
    return created


def _require_admin(user: AuthenticatedUser) -> None:
    if user.role not in {"admin", "owner", "auditor"}:
        raise AppError(
            ErrorCode.ORG_PERMISSION_DENIED,
            "Compliance access requires admin or auditor role.",
        )


@router.get("/v1/orgs/{org_id}/compliance/controls")
def list_controls(
    org_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[ComplianceState, Depends(_get_state)],
) -> dict[str, Any]:
    """Return compliance controls and latest status for `org_id`."""
    _require_admin(user)
    org_ev = state.evidence.get(org_id, [])
    latest = {ev.control_id: ev for ev in org_ev}
    items = [
        {
            **ctrl.model_dump(mode="json"),
            "status": latest[ctrl.id].result if ctrl.id in latest else "unknown",
        }
        for ctrl in state.controls
    ]
    return {"org_id": org_id, "items": items}


@router.get("/v1/orgs/{org_id}/compliance/evidence")
def list_evidence(
    org_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[ComplianceState, Depends(_get_state)],
) -> dict[str, Any]:
    """Return signed compliance evidence records for `org_id`."""
    _require_admin(user)
    items = [ev.model_dump(mode="json") for ev in state.evidence.get(org_id, [])]
    return {"org_id": org_id, "items": items}


@router.post("/v1/orgs/{org_id}/compliance/auditor-links")
def create_auditor_link(
    org_id: str,
    body: AuditorLinkIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[ComplianceState, Depends(_get_state)],
) -> dict[str, Any]:
    """Issue a temporary read-only auditor link for `org_id`."""
    _require_admin(user)
    token = secrets.token_urlsafe(24)
    expires_at = utc_now() + timedelta(hours=body.ttl_hours)
    state.auditor_links[token] = AuditorLink(
        token=token, org_id=org_id, created_by=user.id, expires_at=expires_at
    )
    return {
        "org_id": org_id,
        "token": token,
        "expires_at": expires_at.isoformat(),
        "url": f"/v1/compliance/auditor/{token}",
    }


@router.get("/v1/compliance/auditor/{token}")
def read_auditor_portal(
    token: str,
    state: Annotated[ComplianceState, Depends(_get_state)],
) -> dict[str, Any]:
    """Read compliance controls and evidence via a valid, unexpired auditor token."""
    link = state.auditor_links.get(token)
    if link is None:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid auditor link.")
    if utc_now() >= link.expires_at:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Auditor link has expired.")
    org_ev = [ev.model_dump(mode="json") for ev in state.evidence.get(link.org_id, [])]
    return {
        "org_id": link.org_id,
        "expires_at": link.expires_at.isoformat(),
        "controls": [c.model_dump(mode="json") for c in state.controls],
        "evidence": org_ev,
    }


__all__ = ["AuditorLink", "AuditorLinkIn", "ComplianceState", "router"]
