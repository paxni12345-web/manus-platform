"""Organization seat counting and plan limit enforcement.

Callers: apps/api/routers/members.py, invitations.py, and unit tests.
Constraints: Enforces active + pending seat caps per plan; <= 280 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from packages.contracts.errors import AppError, ErrorCode

DEFAULT_PLAN_SEATS: Final[dict[str, int]] = {
    "free": 3,
    "pro": 10,
    "team": 50,
    "enterprise": 500,
}


@dataclass(frozen=True, slots=True)
class SeatUsage:
    """Snapshot of organization seat consumption."""

    plan_id: str
    limit: int
    active_members: int
    pending_invitations: int

    @property
    def used(self) -> int:
        """Total occupied + reserved seats."""
        return self.active_members + self.pending_invitations

    @property
    def available(self) -> int:
        """Remaining seats before hitting the plan cap."""
        return max(0, self.limit - self.used)


class SeatManager:
    """Computes seat usage and blocks additions exceeding plan limits."""

    def __init__(self, plan_limits: dict[str, int] | None = None) -> None:
        self._limits = dict(DEFAULT_PLAN_SEATS)
        if plan_limits:
            self._limits.update(plan_limits)

    def seat_limit_for_plan(self, plan_id: str) -> int:
        """Return max seats allowed for plan_id (defaults to free tier)."""
        return self._limits.get(plan_id, self._limits["free"])

    def get_usage(
        self,
        plan_id: str,
        active_members: int,
        pending_invitations: int = 0,
    ) -> SeatUsage:
        """Return current SeatUsage summary."""
        return SeatUsage(
            plan_id=plan_id,
            limit=self.seat_limit_for_plan(plan_id),
            active_members=active_members,
            pending_invitations=pending_invitations,
        )

    def ensure_seats_available(
        self,
        plan_id: str,
        active_members: int,
        pending_invitations: int = 0,
        requested: int = 1,
    ) -> SeatUsage:
        """Raise QUOTA_EXCEEDED if adding `requested` seats exceeds plan limit."""
        usage = self.get_usage(plan_id, active_members, pending_invitations)
        if usage.used + requested > usage.limit:
            raise AppError(
                ErrorCode.QUOTA_EXCEEDED,
                f"Organization seat limit ({usage.limit}) reached for plan '{plan_id}'",
            )
        return usage


__all__ = ["DEFAULT_PLAN_SEATS", "SeatManager", "SeatUsage"]
