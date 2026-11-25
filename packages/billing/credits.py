"""High-level atomic credit service wrapping CreditRepository.

Callers: Billing API router, MeteringService, RefundService, CouponService.
Constraints: Strict Decimal; maps ORM rows to contracts.billing.LedgerEntry.
"""

from __future__ import annotations

from decimal import Decimal

from packages.contracts.billing import CreditBalance, LedgerEntry, LedgerKind
from packages.db.models.credit_ledger import CreditLedgerModel
from packages.db.repositories.credit_repo import CreditRepository


def _to_contract(row: CreditLedgerModel) -> LedgerEntry:
    amt = row.amount if isinstance(row.amount, Decimal) else Decimal(str(row.amount))
    return LedgerEntry(
        id=row.id,
        owner=row.owner,
        kind=LedgerKind(row.kind),
        amount=amt,
        task_id=row.task_id,
        ref=row.ref,
        created_at=row.created_at,
    )


class CreditService:
    """Service for granting, consuming, refunding, and expiring credits atomically."""

    def __init__(self, repo: CreditRepository) -> None:
        self.repo = repo

    async def balance(self, owner: str) -> CreditBalance:
        """Return current CreditBalance for owner."""
        return await self.repo.balance(owner)

    async def grant(
        self,
        owner: str,
        amount: Decimal,
        *,
        reason: str = "",
        task_id: str | None = None,
        ref: str = "",
    ) -> LedgerEntry:
        """Grant credits with an optional reason/ref."""
        row = await self.repo.grant(owner, amount, task_id=task_id, ref=ref or reason)
        return _to_contract(row)

    async def consume(
        self,
        owner: str,
        amount: Decimal,
        *,
        reason: str = "",
        task_id: str | None = None,
        ref: str = "",
    ) -> LedgerEntry:
        """Atomically consume credits if available >= amount."""
        row = await self.repo.consume(owner, amount, task_id=task_id, ref=ref or reason)
        return _to_contract(row)

    async def refund(
        self,
        owner: str,
        amount: Decimal,
        *,
        reason: str = "",
        task_id: str | None = None,
        ref: str = "",
    ) -> LedgerEntry:
        """Refund credits back to owner."""
        row = await self.repo.refund(owner, amount, task_id=task_id, ref=ref or reason)
        return _to_contract(row)

    async def expire(
        self,
        owner: str,
        amount: Decimal,
        *,
        reason: str = "expired",
        ref: str = "",
    ) -> LedgerEntry:
        """Expire credits up to available balance."""
        row = await self.repo.expire(owner, amount, ref=ref or reason)
        return _to_contract(row)

    async def list_ledger(
        self,
        owner: str,
        *,
        cursor: str | None = None,
        limit: int = 20,
    ) -> tuple[list[LedgerEntry], str | None, bool]:
        """List keyset-paginated ledger entries for owner."""
        page = await self.repo.list_entries(owner, cursor=cursor, limit=limit)
        return (
            [_to_contract(item) for item in page.items],
            page.next_cursor,
            page.has_more,
        )


__all__ = ["CreditService"]
