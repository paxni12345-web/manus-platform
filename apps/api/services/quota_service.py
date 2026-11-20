"""Tenant quota inspection and enforcement for monthly spend, concurrency, and uploads.

Callers: apps.api.routers.tasks, apps.api.routers.uploads, apps.api.routers.usage.
Constraints: Uses exact Decimal arithmetic; resets monthly spend on new UTC month.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Final

from packages.config.limits import MAX_UPLOAD_FILE_BYTES
from packages.contracts.common import UserId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.usage import QuotaState


@dataclass(frozen=True, slots=True)
class PlanQuotaSpec:
    """Plan-level monthly USD cap, concurrent task cap, and upload byte limit."""

    plan_id: str
    monthly_limit_usd: Decimal
    max_concurrent_tasks: int
    max_upload_bytes: int


PLAN_QUOTAS: Final[dict[str, PlanQuotaSpec]] = {
    "free": PlanQuotaSpec(
        plan_id="free",
        monthly_limit_usd=Decimal("5.00"),
        max_concurrent_tasks=2,
        max_upload_bytes=10 * 1024 * 1024,
    ),
    "pro": PlanQuotaSpec(
        plan_id="pro",
        monthly_limit_usd=Decimal("50.00"),
        max_concurrent_tasks=5,
        max_upload_bytes=MAX_UPLOAD_FILE_BYTES,
    ),
    "team": PlanQuotaSpec(
        plan_id="team",
        monthly_limit_usd=Decimal("200.00"),
        max_concurrent_tasks=10,
        max_upload_bytes=100 * 1024 * 1024,
    ),
    "enterprise": PlanQuotaSpec(
        plan_id="enterprise",
        monthly_limit_usd=Decimal("1000.00"),
        max_concurrent_tasks=25,
        max_upload_bytes=250 * 1024 * 1024,
    ),
}


def get_plan_quota_spec(plan_id: str | None) -> PlanQuotaSpec:
    """Resolve a PlanQuotaSpec by plan_id, defaulting unknown plans to 'free'."""
    key = (plan_id or "free").strip().lower()
    return PLAN_QUOTAS.get(key, PLAN_QUOTAS["free"])


class QuotaService:
    """Evaluates and enforces per-user plan quotas across DB and optional Redis."""

    def __init__(
        self,
        *,
        redis_client: Any = None,
        plan_quotas: dict[str, PlanQuotaSpec] | None = None,
    ) -> None:
        self._redis = redis_client
        self._plans = dict(PLAN_QUOTAS)
        if plan_quotas:
            self._plans.update(plan_quotas)

    def get_plan_spec(self, plan_id: str | None) -> PlanQuotaSpec:
        """Return PlanQuotaSpec for plan_id."""
        key = (plan_id or "free").strip().lower()
        return self._plans.get(key, self._plans["free"])

    async def get_quota_state(
        self,
        uow: Any,
        *,
        user_id: str,
        plan_id: str | None = None,
        now: datetime | None = None,
    ) -> QuotaState:
        """Compute current QuotaState for user_id in the UTC calendar month of `now`."""
        resolved_plan = plan_id
        if resolved_plan is None and hasattr(uow, "users"):
            user = await uow.users.get(user_id)
            if user is not None:
                resolved_plan = getattr(user, "plan_id", "free")
        spec = self.get_plan_spec(resolved_plan)

        ref_now = (
            now.astimezone(UTC) if now and now.tzinfo else (now or datetime.now(UTC))
        )
        if ref_now.tzinfo is None:
            ref_now = ref_now.replace(tzinfo=UTC)

        used_usd = Decimal("0")
        if hasattr(uow, "usage") and hasattr(uow.usage, "sum_month"):
            used_usd = await uow.usage.sum_month(
                user_id, year=ref_now.year, month=ref_now.month, now=ref_now
            )

        active_tasks = 0
        if hasattr(uow, "tasks") and hasattr(uow.tasks, "count_active_by_user"):
            active_tasks = int(await uow.tasks.count_active_by_user(user_id))
        if self._redis is not None:
            raw_reserved = await self._redis.get(f"manus:quota:reserved:{user_id}")
            if raw_reserved is not None:
                active_tasks = max(active_tasks, int(raw_reserved))

        return QuotaState(
            user_id=UserId(user_id),
            plan_name=spec.plan_id,
            monthly_limit_usd=spec.monthly_limit_usd,
            monthly_used_usd=used_usd,
            max_concurrent_tasks=spec.max_concurrent_tasks,
            active_tasks=active_tasks,
        )

    async def check_can_start_task(
        self,
        uow: Any,
        *,
        user_id: str,
        requested_budget_usd: Decimal = Decimal("0"),
        plan_id: str | None = None,
        now: datetime | None = None,
    ) -> QuotaState:
        """Verify concurrent task capacity and monthly USD allowance."""
        if not isinstance(
            requested_budget_usd, Decimal
        ) or requested_budget_usd < Decimal("0"):
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "requested_budget_usd must be a non-negative Decimal.",
            )
        state = await self.get_quota_state(
            uow, user_id=user_id, plan_id=plan_id, now=now
        )
        if state.is_concurrency_exceeded:
            msg = (
                f"Concurrent task limit ({state.max_concurrent_tasks}) "
                f"reached for plan '{state.plan_name}'."
            )
            raise AppError(
                ErrorCode.QUOTA_CONCURRENT_LIMIT,
                msg,
                details={
                    "active_tasks": state.active_tasks,
                    "max_concurrent_tasks": state.max_concurrent_tasks,
                },
            )
        if state.is_budget_exceeded or (
            requested_budget_usd > Decimal("0")
            and state.monthly_used_usd + requested_budget_usd > state.monthly_limit_usd
        ):
            msg = (
                f"Monthly USD quota ({state.monthly_limit_usd}) "
                f"exceeded for plan '{state.plan_name}'."
            )
            raise AppError(
                ErrorCode.QUOTA_EXCEEDED,
                msg,
                details={
                    "monthly_used_usd": str(state.monthly_used_usd),
                    "monthly_limit_usd": str(state.monthly_limit_usd),
                    "remaining_usd": str(state.remaining_usd),
                },
            )
        return state

    def check_upload_size(
        self, size_bytes: int, *, plan_id: str | None = None
    ) -> PlanQuotaSpec:
        """Validate upload file size against plan and platform limits."""
        if isinstance(size_bytes, bool) or size_bytes <= 0:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Upload size_bytes must be a positive integer.",
            )
        spec = self.get_plan_spec(plan_id)
        cap = min(spec.max_upload_bytes, MAX_UPLOAD_FILE_BYTES)
        if size_bytes > cap:
            msg = f"Upload size {size_bytes} exceeds {cap} bytes for '{spec.plan_id}'."
            raise AppError(
                ErrorCode.QUOTA_EXCEEDED,
                msg,
                details={"size_bytes": size_bytes, "max_upload_bytes": cap},
            )
        return spec


__all__ = ["PLAN_QUOTAS", "PlanQuotaSpec", "QuotaService", "get_plan_quota_spec"]
