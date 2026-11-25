"""Async repository for atomic Stripe webhook event claiming/deduplication.

Callers: StripeWebhookHandler and Stripe webhook tests.
Constraints: Atomic INSERT via savepoint; duplicate event IDs return False.
"""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import utc_now
from packages.db.models.stripe_event import StripeEventModel
from packages.db.repositories.base import BaseRepo


class StripeEventRepository(BaseRepo[StripeEventModel]):
    """Repository guaranteeing at-most-once webhook event claiming."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, StripeEventModel)

    async def claim(self, event_id: str, event_type: str = "unknown") -> bool:
        """Atomically claim event_id; return False if already claimed."""
        try:
            async with self.session.begin_nested():
                self.session.add(
                    StripeEventModel(
                        id=event_id,
                        type=event_type,
                        received_at=utc_now(),
                    )
                )
                await self.session.flush()
            return True
        except IntegrityError:
            return False

    async def mark_processed(self, event_id: str) -> None:
        """Record processed_at timestamp for a claimed event."""
        row = await self.get(event_id)
        if row is not None and row.processed_at is None:
            row.processed_at = utc_now()
            await self.session.flush()

    async def is_processed(self, event_id: str) -> bool:
        """Return True if event_id exists and has been marked processed."""
        row = await self.get(event_id)
        return row is not None and row.processed_at is not None


__all__ = ["StripeEventRepository"]
