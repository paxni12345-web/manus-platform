"""Async repository for atomic credit ledger operations (hold/settle/release/grant).

Callers: CreditService, ReserveService, and billing routers/workers.
Constraints: Strict Decimal arithmetic; non-negative available/held; idempotent settle.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from decimal import Decimal
from typing import Any, cast

from sqlalchemy import and_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.billing import CreditBalance, LedgerKind
from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.db.models.credit_ledger import CreditLedgerModel
from packages.db.repositories.base import BaseRepo, KeysetPage, is_postgresql

_OWNER_LOCKS: dict[tuple[int, str], asyncio.Lock] = {}


def _validate_decimal(
    value: Decimal, *, allow_zero: bool = False, name: str = "amount"
) -> Decimal:
    """Reject float/bool and enforce positive (or non-negative) Decimal."""
    if isinstance(cast(object, value), bool | float) or not isinstance(value, Decimal):
        raise AppError(
            ErrorCode.VALIDATION_ERROR, f"{name} must be a Decimal, not float or bool"
        )
    if (allow_zero and value < Decimal("0")) or (
        not allow_zero and value <= Decimal("0")
    ):
        op = ">=" if allow_zero else ">"
        raise AppError(ErrorCode.VALIDATION_ERROR, f"{name} must be {op} 0")
    return value


def _as_decimal(raw: Any) -> Decimal:
    return raw if isinstance(raw, Decimal) else Decimal(str(raw))


_CREDIT_KINDS = frozenset(
    {LedgerKind.grant.value, LedgerKind.refund.value, LedgerKind.release.value}
)


class CreditRepository(BaseRepo[CreditLedgerModel]):
    """Atomic append-only credit ledger repository with hold/settle/release."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, CreditLedgerModel)

    @asynccontextmanager
    async def _lock_owner(self, owner: str) -> AsyncIterator[None]:
        """Serialize balance-mutating operations per owner across coroutines."""
        try:
            bind_id = id(self.session.get_bind())
        except Exception:
            bind_id = 0
        lock = _OWNER_LOCKS.setdefault((bind_id, owner), asyncio.Lock())
        async with lock:
            if is_postgresql(self.session):
                await self.session.execute(
                    text("SELECT pg_advisory_xact_lock(hashtext(:owner))"),
                    {"owner": owner},
                )
            yield

    async def _compute_balance(self, owner: str) -> CreditBalance:
        """Compute exact Decimal available and held balances from ledger rows."""
        rows = await self.list(CreditLedgerModel.owner == owner)
        available, held = Decimal("0"), Decimal("0")
        for row in rows:
            amt = _as_decimal(row.amount)
            available += amt if row.kind in _CREDIT_KINDS else -amt
            if row.kind == LedgerKind.hold.value:
                held += amt
            elif row.kind == LedgerKind.release.value:
                held -= amt
        return CreditBalance(
            owner=owner,
            available=max(available, Decimal("0")),
            held=max(held, Decimal("0")),
        )

    async def balance(self, owner: str) -> CreditBalance:
        """Return current CreditBalance snapshot for owner."""
        return await self._compute_balance(owner)

    async def _append(
        self,
        owner: str,
        kind: LedgerKind,
        amount: Decimal,
        task_id: str | None = None,
        ref: str = "",
    ) -> CreditLedgerModel:
        row = CreditLedgerModel(
            id=new_ulid(),
            owner=owner,
            kind=kind.value,
            amount=amount,
            task_id=task_id,
            ref=ref,
            created_at=utc_now(),
        )
        return await self.add(row)

    async def _credit_entry(
        self,
        owner: str,
        kind: LedgerKind,
        amount: Decimal,
        task_id: str | None,
        ref: str,
    ) -> CreditLedgerModel:
        amt = _validate_decimal(amount)
        async with self._lock_owner(owner):
            return await self._append(owner, kind, amt, task_id, ref)

    async def _debit_entry(
        self,
        owner: str,
        kind: LedgerKind,
        amount: Decimal,
        task_id: str | None,
        ref: str,
        op_name: str,
    ) -> CreditLedgerModel:
        amt = _validate_decimal(amount)
        async with self._lock_owner(owner):
            bal = await self._compute_balance(owner)
            if bal.available < amt:
                msg = (
                    f"Insufficient credits for {op_name}: "
                    f"available={bal.available}, required={amt}"
                )
                raise AppError(ErrorCode.QUOTA_EXCEEDED, msg)
            return await self._append(owner, kind, amt, task_id, ref)

    async def grant(
        self, owner: str, amount: Decimal, *, task_id: str | None = None, ref: str = ""
    ) -> CreditLedgerModel:
        """Grant positive credits to owner."""
        return await self._credit_entry(owner, LedgerKind.grant, amount, task_id, ref)

    async def refund(
        self, owner: str, amount: Decimal, *, task_id: str | None = None, ref: str = ""
    ) -> CreditLedgerModel:
        """Refund positive credits to owner."""
        return await self._credit_entry(owner, LedgerKind.refund, amount, task_id, ref)

    async def consume(
        self, owner: str, amount: Decimal, *, task_id: str | None = None, ref: str = ""
    ) -> CreditLedgerModel:
        """Atomically consume credits if available >= amount."""
        return await self._debit_entry(
            owner, LedgerKind.consume, amount, task_id, ref, "consume"
        )

    async def expire(
        self, owner: str, amount: Decimal, *, ref: str = ""
    ) -> CreditLedgerModel:
        """Atomically expire credits up to available balance."""
        return await self._debit_entry(
            owner, LedgerKind.expire, amount, None, ref, "expire"
        )

    async def hold(
        self, owner: str, amount: Decimal, *, task_id: str | None = None, ref: str = ""
    ) -> CreditLedgerModel:
        """Atomically reserve (hold) credits if available >= amount."""
        return await self._debit_entry(
            owner, LedgerKind.hold, amount, task_id, ref, "hold"
        )

    async def _require_hold(self, hold_id: str) -> tuple[CreditLedgerModel, Decimal]:
        hold_entry = await self.get(hold_id)
        if hold_entry is None or hold_entry.kind != LedgerKind.hold.value:
            raise AppError(ErrorCode.VALIDATION_ERROR, f"Hold {hold_id!r} not found")
        return hold_entry, _as_decimal(hold_entry.amount)

    async def settle(
        self, hold_id: str, actual_amount: Decimal
    ) -> tuple[CreditLedgerModel, CreditLedgerModel | None]:
        """Idempotently settle a hold: release full hold and consume actual_amount."""
        actual = _validate_decimal(actual_amount, allow_zero=True, name="actual_amount")
        hold_entry, hold_amt = await self._require_hold(hold_id)
        if actual > hold_amt:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"actual_amount ({actual}) exceeds hold amount ({hold_amt})",
            )
        owner, tid, settle_ref = (
            hold_entry.owner,
            hold_entry.task_id,
            f"settle:{hold_id}",
        )
        async with self._lock_owner(owner):
            existing = await self.list(
                CreditLedgerModel.owner == owner, CreditLedgerModel.ref == settle_ref
            )
            rel = next(
                (r for r in existing if r.kind == LedgerKind.release.value), None
            )
            con = next(
                (r for r in existing if r.kind == LedgerKind.consume.value), None
            )
            if rel is not None:
                return rel, con
            rel_entry = await self._append(
                owner, LedgerKind.release, hold_amt, tid, settle_ref
            )
            con_entry = (
                await self._append(owner, LedgerKind.consume, actual, tid, settle_ref)
                if actual > Decimal("0")
                else None
            )
            return rel_entry, con_entry

    async def release(self, hold_id: str) -> CreditLedgerModel:
        """Idempotently release an open hold back to available balance."""
        hold_entry, hold_amt = await self._require_hold(hold_id)
        owner = hold_entry.owner
        async with self._lock_owner(owner):
            existing = await self.list(
                CreditLedgerModel.owner == owner,
                CreditLedgerModel.kind == LedgerKind.release.value,
                CreditLedgerModel.ref.in_([f"settle:{hold_id}", f"release:{hold_id}"]),
            )
            if existing:
                return existing[0]
            return await self._append(
                owner,
                LedgerKind.release,
                hold_amt,
                hold_entry.task_id,
                f"release:{hold_id}",
            )

    async def list_entries(
        self, owner: str, *, cursor: str | None = None, limit: int = 20
    ) -> KeysetPage[CreditLedgerModel]:
        """Return keyset-paginated credit ledger entries for owner, newest first."""
        return await self.paginate(
            cursor=cursor,
            limit=limit,
            criteria=(CreditLedgerModel.owner == owner,),
            order_column=CreditLedgerModel.created_at,
            descending=True,
        )

    async def list_open_holds(
        self, *, owner: str | None = None, older_than: datetime | None = None
    ) -> list[CreditLedgerModel]:
        """Return hold entries that have not yet been settled or released."""
        stmt = select(CreditLedgerModel).where(
            CreditLedgerModel.kind == LedgerKind.hold.value
        )
        if owner is not None:
            stmt = stmt.where(CreditLedgerModel.owner == owner)
        if older_than is not None:
            stmt = stmt.where(CreditLedgerModel.created_at < older_than)
        holds = list((await self.session.scalars(stmt)).all())
        if not holds:
            return []
        refs = [f"{p}:{h.id}" for h in holds for p in ("settle", "release")]
        closed_stmt = select(CreditLedgerModel.ref).where(
            and_(
                CreditLedgerModel.kind == LedgerKind.release.value,
                CreditLedgerModel.ref.in_(refs),
            )
        )
        closed_refs = set((await self.session.scalars(closed_stmt)).all())
        return [
            h
            for h in holds
            if f"settle:{h.id}" not in closed_refs
            and f"release:{h.id}" not in closed_refs
        ]


__all__ = ["CreditRepository"]
