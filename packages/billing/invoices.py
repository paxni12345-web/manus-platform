"""Invoice synchronization and PDF link resolution service.

Callers: Billing API router, StripeWebhookHandler, and StripeSyncService.
Constraints: Strict Decimal amounts; maps ORM rows to contracts.billing.Invoice.
"""

from __future__ import annotations

from decimal import Decimal

from packages.contracts.billing import Invoice, PaymentStatus
from packages.db.models.invoice import InvoiceModel
from packages.db.repositories.invoice_repo import InvoiceRepository


def _to_contract(row: InvoiceModel) -> Invoice:
    amt = row.amount if isinstance(row.amount, Decimal) else Decimal(str(row.amount))
    return Invoice(
        id=row.id,
        owner=row.owner,
        stripe_id=row.stripe_id,
        amount=amt,
        currency=row.currency,
        status=PaymentStatus(row.status),
        period=row.period,
        pdf_key=row.pdf_key,
    )


class InvoiceService:
    """Manages Stripe invoice syncing, listing, and PDF download links."""

    def __init__(
        self,
        repo: InvoiceRepository,
        *,
        pdf_base_url: str = "/v1/billing/invoices",
    ) -> None:
        self.repo = repo
        self.pdf_base_url = pdf_base_url.rstrip("/")

    async def sync_from_stripe(
        self,
        *,
        owner: str,
        stripe_id: str,
        amount: Decimal,
        currency: str = "usd",
        status: PaymentStatus = PaymentStatus.pending,
        period: str,
        pdf_key: str | None = None,
    ) -> Invoice:
        """Upsert an invoice synced from Stripe."""
        row = await self.repo.upsert_from_stripe(
            owner=owner,
            stripe_id=stripe_id,
            amount=amount,
            currency=currency,
            status=status,
            period=period,
            pdf_key=pdf_key,
        )
        return _to_contract(row)

    async def list_invoices(
        self,
        owner: str,
        *,
        cursor: str | None = None,
        limit: int = 20,
    ) -> tuple[list[Invoice], str | None, bool]:
        """List keyset-paginated invoices for an owner."""
        page = await self.repo.list_by_owner(owner, cursor=cursor, limit=limit)
        return (
            [_to_contract(item) for item in page.items],
            page.next_cursor,
            page.has_more,
        )

    def get_pdf_url(self, invoice: Invoice) -> str | None:
        """Return PDF URL or storage path if pdf_key is present."""
        if not invoice.pdf_key:
            return None
        if invoice.pdf_key.startswith(("http://", "https://")):
            return invoice.pdf_key
        return f"{self.pdf_base_url}/{invoice.id}/pdf"


__all__ = ["InvoiceService"]
