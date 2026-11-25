"""Async repository for Stripe-synchronized customer invoices.

Callers: Billing invoice service, StripeWebhookHandler, and billing API router.
Constraints: Idempotent upsert by unique stripe_id; Decimal amount only.
"""

from __future__ import annotations

from decimal import Decimal
from typing import cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.billing import PaymentStatus
from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.db.models.invoice import InvoiceModel
from packages.db.repositories.base import BaseRepo, KeysetPage


class InvoiceRepository(BaseRepo[InvoiceModel]):
    """Repository for upserting and listing customer invoices."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, InvoiceModel)

    async def get_by_stripe_id(self, stripe_id: str) -> InvoiceModel | None:
        """Fetch an invoice by its Stripe invoice ID."""
        stmt = select(InvoiceModel).where(InvoiceModel.stripe_id == stripe_id)
        return await self.session.scalar(stmt)

    async def upsert_from_stripe(
        self,
        *,
        owner: str,
        stripe_id: str,
        amount: Decimal,
        currency: str = "usd",
        status: PaymentStatus = PaymentStatus.pending,
        period: str,
        pdf_key: str | None = None,
    ) -> InvoiceModel:
        """Create or update an invoice record keyed by stripe_id."""
        if isinstance(cast(object, amount), bool | float) or amount < Decimal("0"):
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Invoice amount must be a non-negative Decimal",
            )
        existing = await self.get_by_stripe_id(stripe_id)
        if existing is not None:
            existing.owner = owner
            existing.amount = amount
            existing.currency = currency.lower()
            existing.status = status.value
            existing.period = period
            if pdf_key is not None:
                existing.pdf_key = pdf_key
            await self.session.flush()
            return existing

        invoice = InvoiceModel(
            id=new_ulid(),
            owner=owner,
            stripe_id=stripe_id,
            amount=amount,
            currency=currency.lower(),
            status=status.value,
            period=period,
            pdf_key=pdf_key,
        )
        return await self.add(invoice)

    async def list_by_owner(
        self,
        owner: str,
        *,
        cursor: str | None = None,
        limit: int = 20,
    ) -> KeysetPage[InvoiceModel]:
        """List invoices for an owner using keyset pagination, newest first."""
        return await self.paginate(
            cursor=cursor,
            limit=limit,
            criteria=(InvoiceModel.owner == owner,),
            order_column=InvoiceModel.created_at,
            descending=True,
        )


__all__ = ["InvoiceRepository"]
