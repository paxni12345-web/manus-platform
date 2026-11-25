"""LINE broadcast/narrowcast planner with quota check and approval gate."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

BroadcastKind = Literal["broadcast", "narrowcast"]


@dataclass(frozen=True, slots=True)
class QuotaStatus:
    """Monthly LINE Messaging API push quota snapshot."""

    monthly_limit: int
    used_count: int

    @property
    def remaining(self) -> int:
        """Return remaining free/allocated push messages for the month."""
        return max(0, self.monthly_limit - self.used_count)


@dataclass(frozen=True, slots=True)
class BroadcastPlan:
    """Planned LINE broadcast/narrowcast requiring explicit approval before send."""

    kind: BroadcastKind
    estimated_recipients: int
    within_quota: bool
    requires_approval: bool
    warning: str | None = None


def plan_broadcast(
    kind: BroadcastKind,
    *,
    estimated_recipients: int,
    quota: QuotaStatus,
    approved: bool = False,
) -> BroadcastPlan:
    """Plan a broadcast/narrowcast, checking quota and requiring human approval."""
    if estimated_recipients <= 0:
        raise ValueError("estimated_recipients must be positive")
    within_quota = estimated_recipients <= quota.remaining
    warning: str | None = None
    if not within_quota:
        warning = (
            f"Estimated recipients ({estimated_recipients}) exceed remaining quota "
            f"({quota.remaining})"
        )
    elif not approved:
        warning = "Broadcast requires explicit approval before dispatch."

    return BroadcastPlan(
        kind=kind,
        estimated_recipients=estimated_recipients,
        within_quota=within_quota,
        requires_approval=not approved,
        warning=warning,
    )


__all__ = ["BroadcastKind", "BroadcastPlan", "QuotaStatus", "plan_broadcast"]
