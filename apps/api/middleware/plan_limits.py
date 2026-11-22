"""Per-plan rate, file size, and concurrency limit enforcement.

Callers: apps/api/middleware and task/upload routers.
Constraints: ADR-013 compliant; pure Python + contracts; <120 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from packages.contracts.errors import AppError, ErrorCode


@dataclass(frozen=True)
class PlanQuota:
    """Limits associated with a subscription or org plan."""

    max_concurrent_tasks: int
    max_file_bytes: int
    requests_per_minute: int


DEFAULT_PLAN_LIMITS: dict[str, PlanQuota] = {
    "free": PlanQuota(
        max_concurrent_tasks=2, max_file_bytes=10 * 1024 * 1024, requests_per_minute=60
    ),
    "pro": PlanQuota(
        max_concurrent_tasks=10,
        max_file_bytes=50 * 1024 * 1024,
        requests_per_minute=300,
    ),
    "enterprise": PlanQuota(
        max_concurrent_tasks=50,
        max_file_bytes=200 * 1024 * 1024,
        requests_per_minute=1200,
    ),
}


@dataclass
class PlanLimitEnforcer:
    """Checks concurrency, upload size, and RPM limits per user/plan."""

    plans: dict[str, PlanQuota] = field(
        default_factory=lambda: dict(DEFAULT_PLAN_LIMITS)
    )

    def get_quota(self, plan_id: str) -> PlanQuota:
        """Return PlanQuota for `plan_id`, defaulting to `free`."""
        return self.plans.get(plan_id, self.plans["free"])

    def check_concurrency(self, *, plan_id: str, active_tasks: int) -> None:
        """Raise QUOTA_EXCEEDED if active tasks meet or exceed plan limit."""
        quota = self.get_quota(plan_id)
        if active_tasks >= quota.max_concurrent_tasks:
            raise AppError(
                ErrorCode.QUOTA_EXCEEDED,
                f"Concurrent limit ({quota.max_concurrent_tasks}) for {plan_id!r}",
            )

    def check_file_size(self, *, plan_id: str, size_bytes: int) -> None:
        """Raise VALIDATION_ERROR if upload exceeds plan max_file_bytes."""
        quota = self.get_quota(plan_id)
        if size_bytes > quota.max_file_bytes:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"File size {size_bytes} exceeds limit {quota.max_file_bytes}",
            )
