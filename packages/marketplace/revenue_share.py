"""Creator/platform revenue sharing with refund holdback and clawback."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

_CENT = Decimal("0.01")


def _q(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class RevenueEntry:
    """Single sale or refund ledger entry split between creator and platform."""

    transaction_id: str
    creator_id: str
    gross_amount: Decimal
    platform_fee: Decimal
    refund_holdback: Decimal
    creator_net: Decimal
    is_refund: bool = False


@dataclass
class RevenueShareLedger:
    """Tracks marketplace gross sales, platform fees, holdbacks, and refunds."""

    platform_fee_rate: Decimal = Decimal("0.20")
    holdback_rate: Decimal = Decimal("0.10")
    _entries: dict[str, RevenueEntry] = field(default_factory=dict)

    def record_sale(
        self, *, transaction_id: str, creator_id: str, gross_amount: Decimal
    ) -> RevenueEntry:
        """Record a sale and split gross into fee, holdback, and creator net."""
        if transaction_id in self._entries:
            return self._entries[transaction_id]
        if gross_amount < Decimal("0"):
            raise ValueError("gross_amount must be non-negative")

        gross = _q(gross_amount)
        fee = _q(gross * self.platform_fee_rate)
        holdback = _q(gross * self.holdback_rate)
        net = _q(gross - fee - holdback)
        entry = RevenueEntry(
            transaction_id=transaction_id,
            creator_id=creator_id,
            gross_amount=gross,
            platform_fee=fee,
            refund_holdback=holdback,
            creator_net=net,
            is_refund=False,
        )
        self._entries[transaction_id] = entry
        return entry

    def record_refund(
        self, *, refund_id: str, original_transaction_id: str
    ) -> RevenueEntry:
        """Claw back creator net and platform fee proportionally on refund."""
        if refund_id in self._entries:
            return self._entries[refund_id]
        orig = self._entries.get(original_transaction_id)
        if orig is None or orig.is_refund:
            raise ValueError(f"Invalid original transaction: {original_transaction_id}")

        entry = RevenueEntry(
            transaction_id=refund_id,
            creator_id=orig.creator_id,
            gross_amount=-orig.gross_amount,
            platform_fee=-orig.platform_fee,
            refund_holdback=-orig.refund_holdback,
            creator_net=-orig.creator_net,
            is_refund=True,
        )
        self._entries[refund_id] = entry
        return entry

    def creator_balance(self, creator_id: str) -> tuple[Decimal, Decimal, Decimal]:
        """Return (gross_total, holdback_total, net_payable) for a creator."""
        entries = [e for e in self._entries.values() if e.creator_id == creator_id]
        gross = _q(sum((e.gross_amount for e in entries), Decimal("0.00")))
        holdback = _q(sum((e.refund_holdback for e in entries), Decimal("0.00")))
        net = _q(sum((e.creator_net for e in entries), Decimal("0.00")))
        return gross, holdback, net
