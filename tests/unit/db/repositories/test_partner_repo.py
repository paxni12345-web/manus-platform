"""Unit tests for PartnerRepository strict tenant isolation."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest

from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.models.partner import (  # noqa: F401
    PartnerModel,
    PartnerOrgModel,
    WhiteLabelThemeModel,
)
from packages.db.models.quote import ContractModel, QuoteModel  # noqa: F401
from packages.db.repositories.org_repo import OrgRepository
from packages.db.repositories.partner_repo import PartnerRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_partner_repo_sees_only_own_orgs_and_themes() -> None:
    """Partner A only sees its own child orgs, themes, and quotes."""
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            users = UserRepository(session)
            u1 = await users.upsert_from_oauth(
                provider="google", subject="p-u1", email="u1@ex.com", name="U1"
            )
            u2 = await users.upsert_from_oauth(
                provider="google", subject="p-u2", email="u2@ex.com", name="U2"
            )
            orgs = OrgRepository(session)
            org_a = await orgs.create_org(
                name="Child A", slug="child-a", owner_user_id=u1.id
            )
            org_b = await orgs.create_org(
                name="Child B", slug="child-b", owner_user_id=u2.id
            )

            repo = PartnerRepository(session)
            p_a = await repo.create_partner(name="Partner Alpha")
            p_b = await repo.create_partner(name="Partner Beta")
            await repo.add_partner_org(p_a.id, org_a.id)
            await repo.add_partner_org(p_b.id, org_b.id)

            orgs_a = await repo.list_partner_orgs(p_a.id)
            assert [o.org_id for o in orgs_a] == [org_a.id]

            with pytest.raises(AppError) as exc_info:
                await repo.assert_partner_owns_org(p_a.id, org_b.id)
            assert exc_info.value.code == ErrorCode.ORG_PERMISSION_DENIED

            await repo.upsert_theme(
                p_a.id, theme={"brand_name": "Alpha"}, domain="alpha.example.com"
            )
            assert await repo.get_theme(p_b.id) is None

            quote = await repo.create_quote(
                org_id=org_a.id,
                items=[{"sku": "ent-seat", "qty": 10}],
                total=Decimal("500.00"),
                valid_until=utc_now() + timedelta(days=30),
            )
            assert await repo.get_quote(org_b.id, quote.id) is None
            contract = await repo.sign_contract(
                org_id=org_a.id, quote_id=quote.id, terms_ref="msa-2026"
            )
            assert contract.quote_id == quote.id
            await session.commit()
    finally:
        await close_engine(engine)
