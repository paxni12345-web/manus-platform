"""FastAPI router for internal customer support tooling and audited impersonation.

Callers: apps.api, admin support console, and test_admin_support.
Constraints: Strictly requires internal staff role AND MFA verification (else 403).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.marketplace import SupportCase, SupportCaseSeverity

router = APIRouter(tags=["admin-support"])
_STAFF_ROLES = frozenset({"admin", "support", "staff"})


@dataclass
class ImpersonationRecord:
    """Active or ended support impersonation session."""

    id: str
    case_id: str
    admin_id: str
    user_id: str
    reason: str
    expires_at: datetime
    consent: bool
    ended_at: datetime | None = None


@dataclass
class AdminSupportState:
    """In-memory / app.state store for support cases, impersonations, and refunds."""

    cases: dict[str, SupportCase] = field(default_factory=dict)
    impersonations: dict[str, ImpersonationRecord] = field(default_factory=dict)
    refunds: list[dict[str, Any]] = field(default_factory=list)


class SupportCaseCreateIn(BaseModel):
    """Payload to open a support case."""

    org_id: str = Field(min_length=1, max_length=128)
    user_id: str = Field(min_length=1, max_length=128)
    subject: str = Field(min_length=1, max_length=240)
    severity: SupportCaseSeverity = SupportCaseSeverity.medium


class ImpersonateIn(BaseModel):
    """Payload to start a time-bounded impersonation session."""

    reason: str = Field(min_length=5, max_length=512)
    ttl_minutes: int = Field(default=30, ge=5, le=240)
    consent: bool = True


class RefundIn(BaseModel):
    """Payload to issue a support credit/refund."""

    amount: Decimal = Field(gt=Decimal(0))
    reason: str = Field(min_length=5, max_length=512)


def _get_state(request: Request) -> AdminSupportState:
    state = _state_attr(request, "admin_support_state")
    if isinstance(state, AdminSupportState):
        return state
    created = AdminSupportState()
    if getattr(request, "app", None) is not None:
        request.app.state.admin_support_state = created
    return created


def require_staff_mfa(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    x_mfa_verified: Annotated[str | None, Header(alias="X-MFA-Verified")] = None,
) -> AuthenticatedUser:
    """Enforce internal staff role AND MFA verification (403 otherwise)."""
    if user.role not in _STAFF_ROLES:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "Internal staff role required for support tooling.",
        )
    mfa_ok = getattr(user, "mfa_verified", False) is True or (
        x_mfa_verified is not None and x_mfa_verified.lower() == "true"
    )
    if not mfa_ok:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "MFA verification is required for internal support actions.",
        )
    return user


@router.get("/v1/admin/support/cases")
def list_support_cases(
    _staff: Annotated[AuthenticatedUser, Depends(require_staff_mfa)],
    state: Annotated[AdminSupportState, Depends(_get_state)],
) -> dict[str, Any]:
    """List customer support cases for internal staff."""
    items = [c.model_dump(mode="json") for c in state.cases.values()]
    return {"count": len(items), "items": items}


@router.post("/v1/admin/support/cases")
def create_support_case(
    body: SupportCaseCreateIn,
    _staff: Annotated[AuthenticatedUser, Depends(require_staff_mfa)],
    state: Annotated[AdminSupportState, Depends(_get_state)],
) -> dict[str, Any]:
    """Create a support case."""
    case = SupportCase(
        org_id=body.org_id,
        user_id=body.user_id,
        subject=body.subject,
        severity=body.severity,
    )
    state.cases[case.id] = case
    return case.model_dump(mode="json")


@router.post("/v1/admin/support/cases/{case_id}/impersonate")
def start_impersonation(
    case_id: str,
    body: ImpersonateIn,
    staff: Annotated[AuthenticatedUser, Depends(require_staff_mfa)],
    state: Annotated[AdminSupportState, Depends(_get_state)],
) -> dict[str, Any]:
    """Start an audited, time-bounded impersonation session for `case_id`."""
    case = state.cases.get(case_id)
    if case is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Support case not found.")
    rec = ImpersonationRecord(
        id=new_ulid(),
        case_id=case_id,
        admin_id=staff.id,
        user_id=case.user_id,
        reason=body.reason.strip(),
        expires_at=utc_now() + timedelta(minutes=body.ttl_minutes),
        consent=body.consent,
    )
    state.impersonations[rec.id] = rec
    return {
        "session_id": rec.id,
        "case_id": rec.case_id,
        "user_id": rec.user_id,
        "reason": rec.reason,
        "expires_at": rec.expires_at.isoformat(),
    }


@router.post("/v1/admin/support/impersonations/{session_id}/end")
def end_impersonation(
    session_id: str,
    _staff: Annotated[AuthenticatedUser, Depends(require_staff_mfa)],
    state: Annotated[AdminSupportState, Depends(_get_state)],
) -> dict[str, Any]:
    """End an active impersonation session."""
    rec = state.impersonations.get(session_id)
    if rec is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Impersonation session not found.")
    rec.ended_at = utc_now()
    return {"session_id": rec.id, "ended_at": rec.ended_at.isoformat()}


@router.post("/v1/admin/support/cases/{case_id}/refund")
def issue_support_refund(
    case_id: str,
    body: RefundIn,
    staff: Annotated[AuthenticatedUser, Depends(require_staff_mfa)],
    state: Annotated[AdminSupportState, Depends(_get_state)],
) -> dict[str, Any]:
    """Record an audited refund/credit for a support case."""
    if case_id not in state.cases:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Support case not found.")
    entry = {
        "id": new_ulid(),
        "case_id": case_id,
        "staff_id": staff.id,
        "amount": str(body.amount),
        "reason": body.reason,
    }
    state.refunds.append(entry)
    return entry
