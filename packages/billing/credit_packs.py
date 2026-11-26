"""Top-up credit packs with expiration and deterministic consumption order.

Callers: CreditService, checkout top-up handlers, and usage settlers.
Constraints: Strict Decimal arithmetic; consumes packs in declared priority order.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode


class PackCategory(StrEnum):
    """Credit pack categories defining default consumption precedence."""

    promotional = "promotional"
    subscription = "subscription"
    top_up = "top_up"


DEFAULT_CONSUME_ORDER: tuple[PackCategory, ...] = (
    PackCategory.promotional,
    PackCategory.subscription,
    PackCategory.top_up,
)


@dataclass
class CreditPack:
    """Purchased or granted credit pack with remaining balance and optional expiry."""

    owner: str
    category: PackCategory
    initial_amount: Decimal
    remaining_amount: Decimal
    expires_at: datetime | None = None
    pack_id: str = field(default_factory=new_ulid)
    created_at: datetime = field(default_factory=utc_now)

    def is_expired(self, now: datetime) -> bool:
        """Return True if this pack has expired at or before now."""
        return self.expires_at is not None and self.expires_at <= now


@dataclass(frozen=True, slots=True)
class PackDeduction:
    """Single pack deduction record produced during consumption."""

    pack_id: str
    category: PackCategory
    amount: Decimal


class CreditPackWallet:
    """Manages multiple credit packs per owner and consumes them in declared order."""

    def __init__(
        self,
        consume_order: tuple[PackCategory, ...] = DEFAULT_CONSUME_ORDER,
    ) -> None:
        self.consume_order = consume_order
        self._packs: dict[str, list[CreditPack]] = {}

    def add_pack(
        self,
        owner: str,
        category: PackCategory,
        amount: Decimal,
        *,
        expires_at: datetime | None = None,
    ) -> CreditPack:
        """Add a new credit pack for an owner."""
        if amount <= Decimal("0"):
            raise AppError(ErrorCode.VALIDATION_ERROR, "Pack amount must be positive")
        pack = CreditPack(
            owner=owner,
            category=category,
            initial_amount=amount,
            remaining_amount=amount,
            expires_at=expires_at,
        )
        self._packs.setdefault(owner, []).append(pack)
        return pack

    def available_balance(self, owner: str, *, now: datetime | None = None) -> Decimal:
        """Return total non-expired remaining credits for owner."""
        ts = now or utc_now()
        return sum(
            (
                p.remaining_amount
                for p in self._packs.get(owner, [])
                if not p.is_expired(ts) and p.remaining_amount > Decimal("0")
            ),
            Decimal("0"),
        )

    def consume(
        self,
        owner: str,
        amount: Decimal,
        *,
        now: datetime | None = None,
    ) -> list[PackDeduction]:
        """Consume credits across packs in category order, earliest expiry first."""
        if amount <= Decimal("0"):
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Consume amount must be positive"
            )
        ts = now or utc_now()
        if self.available_balance(owner, now=ts) < amount:
            raise AppError(ErrorCode.QUOTA_EXCEEDED, "Insufficient credit pack balance")

        rank = {cat: idx for idx, cat in enumerate(self.consume_order)}
        candidates = [
            p
            for p in self._packs.get(owner, [])
            if not p.is_expired(ts) and p.remaining_amount > Decimal("0")
        ]
        candidates.sort(
            key=lambda p: (
                rank.get(p.category, len(rank)),
                p.expires_at is None,
                p.expires_at or datetime.max,
                p.created_at,
            )
        )

        needed = amount
        deductions: list[PackDeduction] = []
        for pack in candidates:
            if needed <= Decimal("0"):
                break
            take = min(pack.remaining_amount, needed)
            pack.remaining_amount -= take
            needed -= take
            deductions.append(
                PackDeduction(
                    pack_id=pack.pack_id,
                    category=pack.category,
                    amount=take,
                )
            )
        return deductions


__all__ = [
    "DEFAULT_CONSUME_ORDER",
    "CreditPack",
    "CreditPackWallet",
    "PackCategory",
    "PackDeduction",
]
