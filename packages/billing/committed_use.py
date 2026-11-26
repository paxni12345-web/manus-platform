"""Committed-use minimum spend contracts, overage billing, and rollover tracking.

Callers: Enterprise billing cycle evaluator and invoice line-item builders.
Constraints: Strict Decimal arithmetic; carryover >= 0; expired buckets dropped.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode

_QUANTUM = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class CommittedUseContract:
    """Minimum periodic commitment with overage rate and optional rollover."""

    contract_id: str
    owner: str
    period_minimum: Decimal
    overage_rate: Decimal = Decimal("1.00")
    rollover_cap: Decimal = Decimal("0.00")
    rollover_ttl_days: int = 30

    def __post_init__(self) -> None:
        if self.period_minimum < Decimal("0") or self.overage_rate < Decimal("0"):
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Commitment and overage must be >= 0"
            )
        if self.rollover_cap < Decimal("0") or self.rollover_ttl_days < 0:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Rollover cap and TTL must be >= 0"
            )


@dataclass(frozen=True, slots=True)
class RolloverBucket:
    """Unused commitment carried forward until expires_at."""

    amount: Decimal
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class CommittedUseStatement:
    """Settlement summary for one committed-use billing period."""

    contract_id: str
    actual_usage: Decimal
    rollover_applied: Decimal
    minimum_billed: Decimal
    overage_billed: Decimal
    total_billed: Decimal
    new_rollover: RolloverBucket | None
    remaining_rollovers: tuple[RolloverBucket, ...]


def _q(value: Decimal) -> Decimal:
    return value.quantize(_QUANTUM, rounding=ROUND_HALF_UP)


def settle_committed_period(
    contract: CommittedUseContract,
    *,
    actual_usage: Decimal,
    prior_rollovers: Sequence[RolloverBucket] = (),
    period_end: datetime | None = None,
) -> CommittedUseStatement:
    """Evaluate a committed-use period, applying rollovers and capping carryover."""
    if actual_usage < Decimal("0"):
        raise AppError(ErrorCode.VALIDATION_ERROR, "actual_usage must be >= 0")

    now = period_end or utc_now()
    active_buckets = sorted(
        (b for b in prior_rollovers if b.amount > Decimal("0") and b.expires_at > now),
        key=lambda b: b.expires_at,
    )

    minimum_billed = _q(contract.period_minimum)
    uncovered_usage = max(Decimal("0"), actual_usage - contract.period_minimum)

    rollover_applied = Decimal("0")
    remaining: list[RolloverBucket] = []
    for bucket in active_buckets:
        if uncovered_usage <= Decimal("0"):
            remaining.append(bucket)
            continue
        used = min(bucket.amount, uncovered_usage)
        rollover_applied += used
        uncovered_usage -= used
        leftover = bucket.amount - used
        if leftover > Decimal("0"):
            remaining.append(
                RolloverBucket(amount=leftover, expires_at=bucket.expires_at)
            )

    overage_billed = _q(uncovered_usage * contract.overage_rate)
    total_billed = _q(minimum_billed + overage_billed)

    unused_commitment = max(Decimal("0"), contract.period_minimum - actual_usage)
    carry_amount = min(unused_commitment, contract.rollover_cap)
    new_rollover: RolloverBucket | None = None
    if carry_amount > Decimal("0") and contract.rollover_ttl_days > 0:
        new_rollover = RolloverBucket(
            amount=_q(carry_amount),
            expires_at=now + timedelta(days=contract.rollover_ttl_days),
        )
        remaining.append(new_rollover)

    return CommittedUseStatement(
        contract_id=contract.contract_id,
        actual_usage=_q(actual_usage),
        rollover_applied=_q(rollover_applied),
        minimum_billed=minimum_billed,
        overage_billed=overage_billed,
        total_billed=total_billed,
        new_rollover=new_rollover,
        remaining_rollovers=tuple(remaining),
    )


__all__ = [
    "CommittedUseContract",
    "CommittedUseStatement",
    "RolloverBucket",
    "settle_committed_period",
]
