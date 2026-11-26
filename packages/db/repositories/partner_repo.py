"""Async repository for reseller partners, managed orgs, themes, and quotes.

Callers: Partners API router, quotes router, and partner_worker.
Constraints: Strict partner tenant isolation; partners only access own orgs/themes.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.db.models.partner import (
    PartnerModel,
    PartnerOrgModel,
    WhiteLabelThemeModel,
)
from packages.db.models.quote import ContractModel, QuoteModel
from packages.db.repositories.base import BaseRepo


class PartnerRepository:
    """Partner-scoped repository for reseller accounts, orgs, themes, and quotes."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_partner(
        self,
        *,
        name: str,
        tier: str = "silver",
        commission_rate: Decimal = Decimal("0.15"),
        terms_ref: str = "",
    ) -> PartnerModel:
        """Register a new reseller/partner account."""
        return await BaseRepo(self.session, PartnerModel).add(
            PartnerModel(
                id=new_ulid(),
                name=name,
                state="onboarding",
                tier=tier,
                commission_rate=commission_rate,
                terms_ref=terms_ref,
            )
        )

    async def get_partner(self, partner_id: str) -> PartnerModel | None:
        """Fetch a partner account by ID."""
        return await BaseRepo(self.session, PartnerModel).get(partner_id)

    async def add_partner_org(self, partner_id: str, org_id: str) -> PartnerOrgModel:
        """Attach a managed child organization to `partner_id`."""
        existing = await self.session.scalar(
            select(PartnerOrgModel).where(
                PartnerOrgModel.partner_id == partner_id,
                PartnerOrgModel.org_id == org_id,
            )
        )
        if existing is not None:
            return existing
        return await BaseRepo(self.session, PartnerOrgModel).add(
            PartnerOrgModel(id=new_ulid(), partner_id=partner_id, org_id=org_id)
        )

    async def list_partner_orgs(self, partner_id: str) -> list[PartnerOrgModel]:
        """List only organizations managed by `partner_id`."""
        return await BaseRepo(self.session, PartnerOrgModel).list(
            PartnerOrgModel.partner_id == partner_id,
            order_by=(PartnerOrgModel.created_at.desc(),),
        )

    async def assert_partner_owns_org(
        self, partner_id: str, org_id: str
    ) -> PartnerOrgModel:
        """Verify `org_id` belongs to `partner_id`, else raise ORG_PERMISSION_DENIED."""
        link = await self.session.scalar(
            select(PartnerOrgModel).where(
                PartnerOrgModel.partner_id == partner_id,
                PartnerOrgModel.org_id == org_id,
            )
        )
        if link is None:
            raise AppError(
                ErrorCode.ORG_PERMISSION_DENIED,
                "Organization does not belong to this partner.",
            )
        return link

    async def get_theme(self, partner_id: str) -> WhiteLabelThemeModel | None:
        """Return the white-label theme configured for `partner_id`."""
        return await self.session.scalar(
            select(WhiteLabelThemeModel).where(
                WhiteLabelThemeModel.partner_id == partner_id
            )
        )

    async def upsert_theme(
        self,
        partner_id: str,
        *,
        theme: dict[str, Any],
        domain: str | None = None,
        verified_at: datetime | None = None,
    ) -> WhiteLabelThemeModel:
        """Create or update white-label theme settings scoped to `partner_id`."""
        existing = await self.get_theme(partner_id)
        if existing is not None:
            existing.theme = theme
            existing.domain = domain
            existing.verified_at = verified_at
            existing.updated_at = utc_now()
            await self.session.flush()
            return existing
        return await BaseRepo(self.session, WhiteLabelThemeModel).add(
            WhiteLabelThemeModel(
                id=new_ulid(),
                partner_id=partner_id,
                theme=theme,
                domain=domain,
                verified_at=verified_at,
            )
        )

    async def create_quote(
        self,
        *,
        org_id: str,
        items: list[dict[str, Any]],
        total: Decimal,
        valid_until: datetime,
        currency: str = "usd",
    ) -> QuoteModel:
        """Create a draft enterprise sales quote for `org_id`."""
        return await BaseRepo(self.session, QuoteModel).add(
            QuoteModel(
                id=new_ulid(),
                org_id=org_id,
                currency=currency,
                items=items,
                total=total,
                state="draft",
                valid_until=valid_until,
            )
        )

    async def get_quote(self, org_id: str, quote_id: str) -> QuoteModel | None:
        """Return a quote only if it belongs to `org_id`."""
        return await self.session.scalar(
            select(QuoteModel).where(
                QuoteModel.id == quote_id,
                QuoteModel.org_id == org_id,
            )
        )

    async def sign_contract(
        self, *, org_id: str, quote_id: str, terms_ref: str
    ) -> ContractModel:
        """Convert an org-owned quote into a signed contract."""
        quote = await self.get_quote(org_id, quote_id)
        if quote is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Quote not found.")
        quote.state = "converted"
        quote.updated_at = utc_now()
        contract = await BaseRepo(self.session, ContractModel).add(
            ContractModel(
                id=new_ulid(),
                quote_id=quote.id,
                signed_at=utc_now(),
                terms_ref=terms_ref,
            )
        )
        await self.session.flush()
        return contract


__all__ = ["PartnerRepository"]
