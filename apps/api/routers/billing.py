"""FastAPI router for billing plans, Stripe checkout/portal, and subscriptions.

Callers: apps.api.app_factory, Web billing UI, API unit tests.
Constraints: Never imports agent_core, tools, llm, context, or sandbox.
"""

from __future__ import annotations

import importlib
import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import (
    AuthenticatedUser,
    _state_attr,
    get_app_settings,
    get_current_user,
)
from packages.contracts.billing import Plan
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(prefix="/v1/billing", tags=["billing"])

_FALLBACK_PLANS: tuple[Plan, ...] = (
    Plan(
        id="free",
        name="Free",
        monthly_credits=Decimal("500"),
        monthly_price_usd=Decimal("0.00"),
        limits={"max_concurrent_tasks": 1},
        features=("500 monthly credits", "Community support"),
    ),
    Plan(
        id="pro",
        name="Pro",
        monthly_credits=Decimal("5000"),
        monthly_price_usd=Decimal("20.00"),
        limits={"max_concurrent_tasks": 5},
        features=("5,000 monthly credits", "Priority execution"),
    ),
    Plan(
        id="team",
        name="Team",
        monthly_credits=Decimal("25000"),
        monthly_price_usd=Decimal("99.00"),
        limits={"max_concurrent_tasks": 20},
        features=("25,000 monthly credits", "SSO & Audit logs"),
    ),
)


class CheckoutRequestIn(BaseModel):
    """Payload to initiate a Stripe checkout session for plan upgrade or top-up."""

    plan_id: str | None = Field(default=None, min_length=1, max_length=64)
    topup_credits: Decimal | None = Field(default=None, gt=Decimal("0"))
    success_url: str = "https://app.local/billing?checkout=success"
    cancel_url: str = "https://app.local/billing?checkout=cancelled"


class PortalRequestIn(BaseModel):
    """Payload to open the Stripe Customer Billing Portal."""

    return_url: str = "https://app.local/billing"


def _load_plans() -> list[Plan]:
    try:
        mod = importlib.import_module("packages.billing.plans")
        plans = getattr(mod, "DEFAULT_PLANS", None)
        if isinstance(plans, dict):
            return list(plans.values())
        if isinstance(plans, (list, tuple)):
            return list(plans)
    except ImportError:
        pass
    return list(_FALLBACK_PLANS)


def _get_subscription_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "billing_subscriptions")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.billing_subscriptions = created
    return created


def _resolve_entitled_plan(sub: dict[str, Any], *, now: datetime | None = None) -> str:
    current = now or datetime.now(UTC)
    if sub.get("status") == "canceled":
        return "free"
    if sub.get("cancel_at_period_end"):
        end_raw = sub.get("current_period_end")
        if isinstance(end_raw, str):
            end_dt = datetime.fromisoformat(end_raw)
            if current >= end_dt:
                return "free"
    return str(sub.get("plan_id", "free"))


@router.get("/plans")
def list_plans() -> dict[str, Any]:
    """Return available subscription plans."""
    plans = [p.model_dump(mode="json") for p in _load_plans()]
    return {"plans": plans}


def _require_non_production_stripe_fallback() -> None:
    app_env = os.environ.get("APP_ENV")
    if app_env is None:
        try:
            app_env = get_app_settings().app_env
        except Exception:
            app_env = "development"
    if app_env == "production":
        raise AppError(
            ErrorCode.INTERNAL_ERROR,
            "Stripe billing client is not configured in production.",
        )


@router.post("/checkout")
async def create_checkout(
    body: CheckoutRequestIn,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    subs: Annotated[dict[str, dict[str, Any]], Depends(_get_subscription_store)],
) -> dict[str, Any]:
    """Create a Stripe Checkout session bound to the authenticated owner."""
    if body.plan_id is None and body.topup_credits is None:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Either plan_id or topup_credits must be specified.",
        )

    plans_by_id = {p.id: p for p in _load_plans()}
    if body.plan_id is not None and body.plan_id not in plans_by_id:
        raise AppError(ErrorCode.VALIDATION_ERROR, f"Unknown plan_id: {body.plan_id}")

    stripe_client = _state_attr(request, "stripe_client")
    if stripe_client is not None:
        session = await stripe_client.create_checkout_session(
            owner=user.id,
            plan_id=body.plan_id,
            topup_credits=body.topup_credits,
            success_url=body.success_url,
            cancel_url=body.cancel_url,
        )
        return {
            "owner": user.id,
            "session_id": str(session["id"]),
            "url": str(session["url"]),
        }

    _require_non_production_stripe_fallback()
    sid = f"cs_{user.id}_{body.plan_id or 'topup'}"
    if body.plan_id is not None:
        subs[user.id] = {
            "owner": user.id,
            "plan_id": body.plan_id,
            "status": "active",
            "cancel_at_period_end": False,
            "current_period_end": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
        }
    return {
        "owner": user.id,
        "session_id": sid,
        "url": f"https://checkout.stripe.test/c/pay/{sid}",
    }


@router.post("/portal")
async def create_portal(
    body: PortalRequestIn,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> dict[str, Any]:
    """Create a Stripe Customer Portal session for the authenticated owner."""
    stripe_client = _state_attr(request, "stripe_client")
    if stripe_client is not None:
        session = await stripe_client.create_portal_session(
            owner=user.id,
            return_url=body.return_url,
        )
        return {"owner": user.id, "url": str(session["url"])}

    _require_non_production_stripe_fallback()
    return {
        "owner": user.id,
        "url": f"https://billing.stripe.test/p/session/{user.id}",
    }


@router.get("/subscription")
def get_subscription(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    subs: Annotated[dict[str, dict[str, Any]], Depends(_get_subscription_store)],
) -> dict[str, Any]:
    """Return the authenticated owner's subscription and entitlement."""
    sub = subs.get(user.id)
    if sub is None:
        sub = {
            "owner": user.id,
            "plan_id": user.plan_id,
            "status": "active",
            "cancel_at_period_end": False,
            "current_period_end": None,
        }
    entitled = _resolve_entitled_plan(sub)
    return {**sub, "owner": user.id, "entitled_plan_id": entitled}


@router.post("/subscription/cancel")
def cancel_subscription(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    subs: Annotated[dict[str, dict[str, Any]], Depends(_get_subscription_store)],
) -> dict[str, Any]:
    """Schedule subscription cancellation at period end for the authenticated owner."""
    sub = subs.get(user.id)
    if sub is None:
        sub = {
            "owner": user.id,
            "plan_id": user.plan_id,
            "status": "active",
            "cancel_at_period_end": True,
            "current_period_end": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
        }
        subs[user.id] = sub
    else:
        sub["cancel_at_period_end"] = True
    return {**sub, "entitled_plan_id": _resolve_entitled_plan(sub)}


@router.get("/invoices")
def list_invoices(
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> dict[str, Any]:
    """List invoices owned by the authenticated user."""
    store = _state_attr(request, "billing_invoices")
    items = store if isinstance(store, list) else []
    owned = [
        inv
        for inv in items
        if getattr(inv, "owner", None) == user.id
        or (isinstance(inv, dict) and inv.get("owner") == user.id)
    ]
    return {"owner": user.id, "invoices": owned}


__all__ = ["CheckoutRequestIn", "PortalRequestIn", "router"]
