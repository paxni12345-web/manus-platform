"""Tests for E24 marketplace, partner, quote, and support contracts."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from packages.contracts.marketplace import (
    Listing,
    ListingStatus,
    ListingType,
    PartnerAccount,
    PayoutStatement,
    PricingModel,
    Quote,
    QuoteLineItem,
    Review,
    Submission,
    SupportCase,
    WhiteLabelTheme,
)


def test_listing_and_review_defaults() -> None:
    listing = Listing(
        listing_type=ListingType.skill,
        slug="thai-vat-helper",
        title="Thai VAT Helper",
        owner_id="user_1",
        version="1.0.0",
        pricing_model=PricingModel.one_time,
        price_amount=Decimal("29.00"),
    )
    assert listing.status == ListingStatus.draft
    review = Review(listing_id=listing.id, author_id="buyer_1", rating=5)
    assert review.verified_install is True


def test_submission_rejects_self_review() -> None:
    with pytest.raises(ValidationError):
        Submission(
            listing_id="lst_1",
            submitter_id="alice",
            version="1.0.0",
            artifact_hash="a" * 32,
            reviewer_id="alice",
        )


def test_payout_statement_net_validation() -> None:
    payout = PayoutStatement(
        creator_id="creator_1",
        period="2026-11",
        gross_amount=Decimal("100.00"),
        platform_fee=Decimal("15.00"),
        refund_holdback=Decimal("5.00"),
        net_amount=Decimal("80.00"),
        approvers=("fin_1", "fin_2"),
        kyc_verified=True,
        provider_ref="po_ext_123",
    )
    assert payout.net_amount == Decimal("80.00")

    with pytest.raises(ValidationError):
        PayoutStatement(
            creator_id="creator_1",
            period="2026-11",
            gross_amount=Decimal("100.00"),
            platform_fee=Decimal("15.00"),
            net_amount=Decimal("90.00"),
        )


def test_partner_whitelabel_quote_and_support_case() -> None:
    partner = PartnerAccount(org_id="org_p", name="Acme Reseller")
    theme = WhiteLabelTheme(
        partner_id=partner.id,
        brand_name="Acme AI",
        logo_url="https://cdn.example/logo.svg",
        primary_hex="#1D4ED8",
        background_hex="#FFFFFF",
        text_hex="#111827",
        contrast_ratio=Decimal("12.6"),
    )
    quote = Quote(
        org_id="org_cust",
        items=(
            QuoteLineItem(
                sku="ENT-SEAT",
                description="Enterprise Seat",
                qty=10,
                unit_price=Decimal("49.00"),
            ),
        ),
        tax_amount=Decimal("34.30"),
        total_amount=Decimal("524.30"),
        valid_until=datetime.now(UTC) + timedelta(days=30),
    )
    case = SupportCase(org_id="org_cust", user_id="u_1", subject="Billing check")
    assert theme.partner_id == partner.id
    assert quote.total_amount == Decimal("524.30")
    assert case.subject == "Billing check"
