"""FastAPI router for enterprise sales quotes and contract conversion.

Callers: apps.api and web billing QuoteBuilder UI.
Constraints: Computes totals deterministically from QuoteLineItem items & discounts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.marketplace import Quote, QuoteLineItem, QuoteStatus

router = APIRouter(tags=["quotes"])


@dataclass
class QuoteState:
    """In-memory / app.state store for enterprise quotes."""

    quotes: dict[str, Quote] = field(default_factory=dict)


class QuoteCreateIn(BaseModel):
    """Payload to generate an enterprise quote."""

    org_id: str = Field(min_length=1, max_length=128)
    currency: str = Field(default="usd", min_length=3, max_length=8)
    items: list[QuoteLineItem] = Field(min_length=1)
    tax_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal(0))
    valid_days: int = Field(default=30, ge=1, le=365)


def _get_state(request: Request) -> QuoteState:
    state = _state_attr(request, "quote_state")
    if isinstance(state, QuoteState):
        return state
    created = QuoteState()
    if getattr(request, "app", None) is not None:
        request.app.state.quote_state = created
    return created


def _compute_total(items: list[QuoteLineItem], tax_amount: Decimal) -> Decimal:
    subtotal = Decimal("0.00")
    for item in items:
        factor = (Decimal(100) - item.discount_pct) / Decimal(100)
        subtotal += item.unit_price * item.qty * factor
    return (subtotal + tax_amount).quantize(Decimal("0.01"))


@router.post("/v1/quotes")
def create_quote(
    body: QuoteCreateIn,
    _user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[QuoteState, Depends(_get_state)],
) -> dict[str, Any]:
    """Create a draft enterprise quote with computed total."""
    total = _compute_total(body.items, body.tax_amount)
    quote = Quote(
        org_id=body.org_id,
        currency=body.currency,
        items=tuple(body.items),
        tax_amount=body.tax_amount,
        total_amount=total,
        valid_until=utc_now() + timedelta(days=body.valid_days),
    )
    state.quotes[quote.id] = quote
    return quote.model_dump(mode="json")


@router.get("/v1/quotes/{quote_id}")
def get_quote(
    quote_id: str,
    _user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[QuoteState, Depends(_get_state)],
) -> dict[str, Any]:
    """Retrieve a quote by ID."""
    quote = state.quotes.get(quote_id)
    if quote is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Quote not found.")
    return quote.model_dump(mode="json")


@router.post("/v1/quotes/{quote_id}/accept")
def accept_quote(
    quote_id: str,
    _user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[QuoteState, Depends(_get_state)],
) -> dict[str, Any]:
    """Accept a valid quote and transition it to accepted state."""
    quote = state.quotes.get(quote_id)
    if quote is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Quote not found.")
    if quote.valid_until <= utc_now():
        raise AppError(ErrorCode.INVALID_TRANSITION, "Quote has expired.")
    updated = quote.model_copy(update={"status": QuoteStatus.accepted})
    state.quotes[quote_id] = updated
    return updated.model_dump(mode="json")
