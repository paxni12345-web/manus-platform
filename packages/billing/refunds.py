"""Credit refund policy and service for task failures and cancellations.

Callers: Task failure handlers, billing API router, and worker settler.
Constraints: System failures refund consumed credits; user cancellations do not.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from packages.billing.credits import CreditService
from packages.contracts.billing import LedgerEntry
from packages.contracts.errors import AppError, ErrorCode


class RefundReason(StrEnum):
    """Enumerated reasons determining refund eligibility."""

    system_failure = "system_failure"
    timeout_before_start = "timeout_before_start"
    duplicate_charge = "duplicate_charge"
    user_cancelled = "user_cancelled"


@dataclass(frozen=True, slots=True)
class RefundDecision:
    """Outcome of applying the refund policy to a task."""

    eligible: bool
    refundable_amount: Decimal
    reason: RefundReason
    note: str


def evaluate_refund_policy(
    reason: RefundReason,
    *,
    consumed_credits: Decimal,
) -> RefundDecision:
    """Determine refundable credit amount based on explicit platform policy."""
    if consumed_credits < Decimal("0"):
        raise AppError(
            ErrorCode.VALIDATION_ERROR, "consumed_credits must be non-negative"
        )
    if reason == RefundReason.user_cancelled:
        return RefundDecision(
            eligible=False,
            refundable_amount=Decimal("0"),
            reason=reason,
            note="Consumed credits are not refunded on user cancellation",
        )
    return RefundDecision(
        eligible=consumed_credits > Decimal("0"),
        refundable_amount=consumed_credits,
        reason=reason,
        note=f"Full refund approved for {reason.value}",
    )


class RefundService:
    """Applies RefundPolicy and credits the owner's ledger when eligible."""

    def __init__(self, credit_service: CreditService) -> None:
        self.credit_service = credit_service

    async def process_refund(
        self,
        *,
        owner: str,
        task_id: str,
        reason: RefundReason,
        consumed_credits: Decimal,
    ) -> tuple[RefundDecision, LedgerEntry | None]:
        """Evaluate refund policy and issue a credit refund if eligible."""
        decision = evaluate_refund_policy(reason, consumed_credits=consumed_credits)
        if not decision.eligible or decision.refundable_amount <= Decimal("0"):
            return decision, None
        entry = await self.credit_service.refund(
            owner,
            decision.refundable_amount,
            task_id=task_id,
            ref=f"refund:{reason.value}:{task_id}",
        )
        return decision, entry


__all__ = [
    "RefundDecision",
    "RefundReason",
    "RefundService",
    "evaluate_refund_policy",
]
