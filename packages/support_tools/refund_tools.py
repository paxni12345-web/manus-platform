"""Support refund and credit-grant workflow with per-agent caps and dual approval.

Callers: Support admin portal and ticket resolution actions.
Constraints: Strict Decimal caps; requires second approver when amount exceeds cap.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode


class AdjustmentKind(StrEnum):
    """Support financial adjustment type."""

    refund = "refund"
    goodwill_credit = "goodwill_credit"


class AdjustmentStatus(StrEnum):
    """Approval lifecycle state of a support adjustment."""

    pending_approval = "pending_approval"
    approved = "approved"
    rejected = "rejected"


@dataclass(frozen=True, slots=True)
class SupportAdjustment:
    """Support refund or credit request with cap and dual-approval tracking."""

    adjustment_id: str
    kind: AdjustmentKind
    target_owner: str
    amount: Decimal
    currency: str
    reason: str
    ticket_id: str
    requested_by: str
    approved_by: str | None
    status: AdjustmentStatus
    created_at: datetime


class SupportRefundService:
    """Enforces per-agent refund/credit caps and second-approver sign-off."""

    def __init__(self, *, per_agent_cap: Decimal = Decimal("50.00")) -> None:
        if per_agent_cap < Decimal("0"):
            raise AppError(ErrorCode.VALIDATION_ERROR, "per_agent_cap must be >= 0")
        self.per_agent_cap = per_agent_cap
        self._adjustments: dict[str, SupportAdjustment] = {}

    def request_adjustment(
        self,
        *,
        kind: AdjustmentKind,
        target_owner: str,
        amount: Decimal,
        currency: str = "USD",
        reason: str,
        ticket_id: str,
        requested_by: str,
    ) -> SupportAdjustment:
        """Create adjustment; auto-approve if <= cap, else require second approver."""
        if amount <= Decimal("0"):
            raise AppError(ErrorCode.VALIDATION_ERROR, "amount must be positive")
        if not reason.strip() or not ticket_id.strip():
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "reason and ticket_id are required"
            )

        within_cap = amount <= self.per_agent_cap
        adj = SupportAdjustment(
            adjustment_id=f"adj_{new_ulid()}",
            kind=kind,
            target_owner=target_owner,
            amount=amount,
            currency=currency.upper(),
            reason=reason.strip(),
            ticket_id=ticket_id.strip(),
            requested_by=requested_by,
            approved_by=requested_by if within_cap else None,
            status=(
                AdjustmentStatus.approved
                if within_cap
                else AdjustmentStatus.pending_approval
            ),
            created_at=utc_now(),
        )
        self._adjustments[adj.adjustment_id] = adj
        return adj

    def approve_adjustment(
        self, adjustment_id: str, *, approver_id: str
    ) -> SupportAdjustment:
        """Approve a pending adjustment using a distinct second approver."""
        adj = self._adjustments.get(adjustment_id)
        if adj is None:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Unknown adjustment_id")
        if adj.status != AdjustmentStatus.pending_approval:
            raise AppError(
                ErrorCode.INVALID_TRANSITION,
                f"Adjustment is already {adj.status.value}",
            )
        if approver_id == adj.requested_by:
            raise AppError(
                ErrorCode.AUTH_FORBIDDEN,
                "Second approver must be different from requesting agent",
            )
        updated = SupportAdjustment(
            adjustment_id=adj.adjustment_id,
            kind=adj.kind,
            target_owner=adj.target_owner,
            amount=adj.amount,
            currency=adj.currency,
            reason=adj.reason,
            ticket_id=adj.ticket_id,
            requested_by=adj.requested_by,
            approved_by=approver_id,
            status=AdjustmentStatus.approved,
            created_at=adj.created_at,
        )
        self._adjustments[adjustment_id] = updated
        return updated


__all__ = [
    "AdjustmentKind",
    "AdjustmentStatus",
    "SupportAdjustment",
    "SupportRefundService",
]
