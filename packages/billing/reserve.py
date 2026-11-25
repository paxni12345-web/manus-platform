"""Credit reservation service: hold -> settle -> release + orphaned hold sweep.

Callers: agent_core.integration.billing_flow, billing_settler worker.
Constraints: Strict Decimal; idempotent settle/release; orphaned holds swept by age.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

from packages.billing.credits import _to_contract
from packages.contracts.billing import LedgerEntry
from packages.contracts.common import utc_now
from packages.db.repositories.credit_repo import CreditRepository


class ReserveService:
    """Manages pre-task credit holds, post-task settlement, and orphan sweeps."""

    def __init__(self, repo: CreditRepository) -> None:
        self.repo = repo

    async def hold_for_task(
        self,
        owner: str,
        task_id: str,
        budget: Decimal,
        *,
        ref: str = "",
    ) -> LedgerEntry:
        """Reserve budget credits before task execution."""
        row = await self.repo.hold(
            owner,
            budget,
            task_id=task_id,
            ref=ref or f"hold:{task_id}",
        )
        return _to_contract(row)

    async def settle_task(
        self,
        hold_id: str,
        actual_cost: Decimal,
    ) -> tuple[LedgerEntry, LedgerEntry | None]:
        """Settle a held reservation for actual_cost, releasing unused remainder."""
        rel_row, con_row = await self.repo.settle(hold_id, actual_cost)
        return _to_contract(rel_row), (_to_contract(con_row) if con_row else None)

    async def release_hold(self, hold_id: str) -> LedgerEntry:
        """Release an entire hold back to available balance."""
        row = await self.repo.release(hold_id)
        return _to_contract(row)

    async def sweep_orphaned_holds(
        self,
        max_age_seconds: int = 3600,
        *,
        now: datetime | None = None,
        owner: str | None = None,
    ) -> list[str]:
        """Release all open holds older than max_age_seconds and return their IDs."""
        cutoff = (now or utc_now()) - timedelta(seconds=max_age_seconds)
        orphans = await self.repo.list_open_holds(owner=owner, older_than=cutoff)
        released_ids: list[str] = []
        for hold in orphans:
            await self.repo.release(hold.id)
            released_ids.append(hold.id)
        return released_ids


__all__ = ["ReserveService"]
