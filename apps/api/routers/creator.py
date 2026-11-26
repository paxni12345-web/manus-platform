"""FastAPI router for creator dashboard, submissions, and payout requests.

Callers: apps.api, web creator portal, and test_creator.
Constraints: Creators only see and manage their own listings, submissions, and payouts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.marketplace import (
    Listing,
    PayoutStatement,
    Submission,
)

router = APIRouter(tags=["creator"])


@dataclass
class CreatorState:
    """In-memory / app.state store for creator listings, submissions, and payouts."""

    listings: dict[str, Listing] = field(default_factory=dict)
    submissions: dict[str, Submission] = field(default_factory=dict)
    payouts: dict[str, PayoutStatement] = field(default_factory=dict)


class SubmissionCreateIn(BaseModel):
    """Payload to submit a listing version for automated scan and review."""

    listing_id: str = Field(min_length=1, max_length=128)
    version: str = Field(min_length=1, max_length=32)
    artifact_hash: str = Field(min_length=16, max_length=128)


class PayoutRequestIn(BaseModel):
    """Payload to request a creator payout disbursement."""

    period: str = Field(min_length=4, max_length=32)
    gross_amount: Decimal = Field(gt=Decimal(0))
    platform_fee: Decimal = Field(ge=Decimal(0))
    refund_holdback: Decimal = Field(default=Decimal("0.00"), ge=Decimal(0))
    kyc_verified: bool = True


def _get_state(request: Request) -> CreatorState:
    state = _state_attr(request, "creator_state")
    if isinstance(state, CreatorState):
        return state
    created = CreatorState()
    if getattr(request, "app", None) is not None:
        request.app.state.creator_state = created
    return created


@router.get("/v1/creator/listings")
def list_creator_listings(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[CreatorState, Depends(_get_state)],
) -> dict[str, Any]:
    """Return only listings owned by the authenticated creator."""
    owned = [
        item.model_dump(mode="json")
        for item in state.listings.values()
        if item.owner_id == user.id
    ]
    return {"creator_id": user.id, "count": len(owned), "items": owned}


@router.post("/v1/creator/submissions")
def submit_listing_version(
    body: SubmissionCreateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[CreatorState, Depends(_get_state)],
) -> dict[str, Any]:
    """Submit a bundle for an owned listing; rejects others' listings."""
    listing = state.listings.get(body.listing_id)
    if listing is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Listing not found.")
    if listing.owner_id != user.id:
        raise AppError(
            ErrorCode.ORG_PERMISSION_DENIED,
            "Creators may only submit versions for their own listings.",
        )
    sub = Submission(
        listing_id=body.listing_id,
        submitter_id=user.id,
        version=body.version,
        artifact_hash=body.artifact_hash,
    )
    state.submissions[sub.id] = sub
    return sub.model_dump(mode="json")


@router.get("/v1/creator/submissions")
def list_creator_submissions(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[CreatorState, Depends(_get_state)],
) -> dict[str, Any]:
    """List submissions belonging to the authenticated creator."""
    items = [
        sub.model_dump(mode="json")
        for sub in state.submissions.values()
        if sub.submitter_id == user.id
    ]
    return {"creator_id": user.id, "count": len(items), "items": items}


@router.get("/v1/creator/payouts")
def list_creator_payouts(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[CreatorState, Depends(_get_state)],
) -> dict[str, Any]:
    """Return payout statements belonging strictly to the authenticated creator."""
    items = [
        p.model_dump(mode="json")
        for p in state.payouts.values()
        if p.creator_id == user.id
    ]
    return {"creator_id": user.id, "count": len(items), "items": items}


@router.post("/v1/creator/payouts")
def request_creator_payout(
    body: PayoutRequestIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[CreatorState, Depends(_get_state)],
) -> dict[str, Any]:
    """Create a payout statement for the authenticated creator."""
    net = body.gross_amount - body.platform_fee - body.refund_holdback
    if net < Decimal(0):
        raise AppError(ErrorCode.VALIDATION_ERROR, "Net payout cannot be negative.")
    stmt = PayoutStatement(
        creator_id=user.id,
        period=body.period,
        gross_amount=body.gross_amount,
        platform_fee=body.platform_fee,
        refund_holdback=body.refund_holdback,
        net_amount=net,
        kyc_verified=body.kyc_verified,
    )
    state.payouts[stmt.id] = stmt
    return stmt.model_dump(mode="json")
