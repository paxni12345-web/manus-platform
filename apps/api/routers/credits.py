"""FastAPI router for credit balance, append-only ledger, and top-up checkout.

Callers: apps.api.app_factory, Web credits UI, API unit tests.
Constraints: Never imports agent_core, tools, llm, context, or sandbox.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.billing import (
    CreditBalance,
    LedgerEntry,
    LedgerKind,
    net_ledger_delta,
)

router = APIRouter(prefix="/v1/credits", tags=["credits"])


class TopUpRequestIn(BaseModel):
    """Payload to initiate a credit top-up checkout session."""

    credits: Decimal = Field(gt=Decimal("0"))
    amount_usd: Decimal | None = Field(default=None, gt=Decimal("0"))
    success_url: str = "https://app.local/billing/credits?topup=success"
    cancel_url: str = "https://app.local/billing/credits?topup=cancelled"


def _get_ledger_store(request: Request) -> list[LedgerEntry]:
    store = _state_attr(request, "credit_ledger_store")
    if isinstance(store, list):
        return store
    created: list[LedgerEntry] = []
    if getattr(request, "app", None) is not None:
        request.app.state.credit_ledger_store = created
    return created


def _compute_balance(owner: str, entries: list[LedgerEntry]) -> CreditBalance:
    owner_entries = [e for e in entries if e.owner == owner]
    available = max(Decimal("0"), net_ledger_delta(owner_entries))
    held = Decimal("0")
    for entry in owner_entries:
        if entry.kind == LedgerKind.hold:
            held += entry.amount
        elif entry.kind in {
            LedgerKind.release,
            LedgerKind.consume,
        } and entry.ref.startswith("hold:"):
            held = max(Decimal("0"), held - entry.amount)
    return CreditBalance(owner=owner, available=available, held=held)


@router.get("")
async def get_credits(
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    ledger: Annotated[list[LedgerEntry], Depends(_get_ledger_store)],
) -> dict[str, Any]:
    """Return current available and held credit balance for the authenticated owner."""
    credit_service = _state_attr(request, "credit_service")
    if credit_service is not None:
        bal = await credit_service.get_balance(user.id)
        if isinstance(bal, CreditBalance):
            return {**bal.model_dump(mode="json"), "total": str(bal.total)}
        return dict(bal)

    bal = _compute_balance(user.id, ledger)
    return {**bal.model_dump(mode="json"), "total": str(bal.total)}


@router.get("/ledger")
async def get_credit_ledger(
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    ledger: Annotated[list[LedgerEntry], Depends(_get_ledger_store)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    """Return paginated credit ledger entries owned by the authenticated user."""
    credit_service = _state_attr(request, "credit_service")
    if credit_service is not None and hasattr(credit_service, "list_ledger"):
        entries = await credit_service.list_ledger(user.id, limit=limit, offset=offset)
        items = [
            e.model_dump(mode="json") if isinstance(e, LedgerEntry) else dict(e)
            for e in entries
        ]
        return {"owner": user.id, "items": items, "count": len(items)}

    owner_entries = [e for e in ledger if e.owner == user.id]
    page_items = owner_entries[offset : offset + limit]
    return {
        "owner": user.id,
        "items": [e.model_dump(mode="json") for e in page_items],
        "count": len(owner_entries),
        "net_delta": str(net_ledger_delta(owner_entries)),
    }


@router.post("/topup")
async def topup_credits(
    body: TopUpRequestIn,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> dict[str, Any]:
    """Initiate a Stripe checkout session for purchasing additional credits."""
    stripe_client = _state_attr(request, "stripe_client")
    if stripe_client is not None:
        session = await stripe_client.create_checkout_session(
            owner=user.id,
            plan_id=None,
            topup_credits=body.credits,
            success_url=body.success_url,
            cancel_url=body.cancel_url,
        )
        return {
            "owner": user.id,
            "credits": str(body.credits),
            "session_id": str(session["id"]),
            "url": str(session["url"]),
        }

    sid = f"cs_topup_{user.id}_{int(body.credits)}"
    return {
        "owner": user.id,
        "credits": str(body.credits),
        "session_id": sid,
        "url": f"https://checkout.stripe.test/c/pay/{sid}",
    }


__all__ = ["TopUpRequestIn", "router"]
