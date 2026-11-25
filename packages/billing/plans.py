"""Subscription plan definitions (free, pro, team, enterprise).

Callers: Billing API router, Checkout builder, DunningService, and web UI.
Constraints: Strict Decimal pricing/credits; immutable Plan contracts.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Final

from packages.contracts.billing import Plan
from packages.contracts.errors import AppError, ErrorCode

DEFAULT_PLANS: Final[dict[str, Plan]] = {
    "free": Plan(
        id="free",
        name="Free",
        monthly_credits=Decimal("500"),
        monthly_price_usd=Decimal("0.00"),
        limits={
            "max_concurrent_tasks": 1,
            "max_task_credits": 100,
            "max_daily_tasks": 10,
            "max_seats": 1,
        },
        features=("basic_tools", "web_search"),
    ),
    "pro": Plan(
        id="pro",
        name="Pro",
        monthly_credits=Decimal("5000"),
        monthly_price_usd=Decimal("20.00"),
        limits={
            "max_concurrent_tasks": 5,
            "max_task_credits": 1000,
            "max_daily_tasks": 100,
            "max_seats": 1,
        },
        features=("basic_tools", "web_search", "sandbox_pro", "priority_queue"),
    ),
    "team": Plan(
        id="team",
        name="Team",
        monthly_credits=Decimal("25000"),
        monthly_price_usd=Decimal("99.00"),
        limits={
            "max_concurrent_tasks": 20,
            "max_task_credits": 5000,
            "max_daily_tasks": 500,
            "max_seats": 10,
        },
        features=(
            "basic_tools",
            "web_search",
            "sandbox_pro",
            "priority_queue",
            "shared_workspace",
            "rbac",
        ),
    ),
    "enterprise": Plan(
        id="enterprise",
        name="Enterprise",
        monthly_credits=Decimal("150000"),
        monthly_price_usd=Decimal("499.00"),
        limits={
            "max_concurrent_tasks": 100,
            "max_task_credits": 50000,
            "max_daily_tasks": 5000,
            "max_seats": 500,
        },
        features=(
            "basic_tools",
            "web_search",
            "sandbox_pro",
            "priority_queue",
            "shared_workspace",
            "rbac",
            "sso_scim",
            "dedicated_support",
        ),
    ),
}


def get_plan(plan_id: str) -> Plan:
    """Return a canonical Plan by ID or raise AppError(VALIDATION_ERROR)."""
    plan = DEFAULT_PLANS.get(plan_id)
    if plan is None:
        raise AppError(ErrorCode.VALIDATION_ERROR, f"Unknown plan_id: {plan_id!r}")
    return plan


def list_plans() -> list[Plan]:
    """Return all plans ordered from free to enterprise."""
    return [DEFAULT_PLANS[k] for k in ("free", "pro", "team", "enterprise")]


def plan_supports_feature(plan_id: str, feature: str) -> bool:
    """Return True if the plan includes the given feature flag."""
    return feature in get_plan(plan_id).features


__all__ = ["DEFAULT_PLANS", "get_plan", "list_plans", "plan_supports_feature"]
