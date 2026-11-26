"""Contracts for E24 marketplace listings, partners, white-label, and support."""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from packages.contracts.common import Money, UtcDateTime, new_ulid, utc_now


class _StrictContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ListingType(StrEnum):
    """Supported marketplace asset categories."""

    skill = "skill"
    connector = "connector"
    template = "template"
    agent = "agent"


class ListingVisibility(StrEnum):
    """Visibility levels for published marketplace listings."""

    public = "public"
    unlisted = "unlisted"
    org_only = "org_only"


class ListingStatus(StrEnum):
    """Lifecycle states of a marketplace listing."""

    draft = "draft"
    in_review = "in_review"
    published = "published"
    suspended = "suspended"
    withdrawn = "withdrawn"


class PricingModel(StrEnum):
    """Monetization structures supported by marketplace listings."""

    free = "free"
    one_time = "one_time"
    subscription = "subscription"
    usage = "usage"


class Listing(_StrictContract):
    """Marketplace catalog item metadata and commercial settings."""

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    listing_type: ListingType
    slug: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=160)
    owner_id: str = Field(min_length=1, max_length=128)
    version: str = Field(min_length=1, max_length=32)
    pricing_model: PricingModel = PricingModel.free
    price_amount: Money = Field(default=Decimal("0.00"), ge=Decimal(0))
    currency: str = Field(default="usd", min_length=3, max_length=8)
    visibility: ListingVisibility = ListingVisibility.public
    status: ListingStatus = ListingStatus.draft
    license_spdx: str = Field(default="MIT", min_length=1, max_length=64)
    permissions: tuple[str, ...] = ()
    rating_avg: Decimal = Field(default=Decimal("0.00"), ge=Decimal(0), le=Decimal(5))
    install_count: int = Field(default=0, ge=0)
    created_at: UtcDateTime = Field(default_factory=utc_now)


class SubmissionStatus(StrEnum):
    """Verification pipeline stages for submitted marketplace bundles."""

    pending_scan = "pending_scan"
    scan_failed = "scan_failed"
    pending_review = "pending_review"
    approved = "approved"
    rejected = "rejected"


class Submission(_StrictContract):
    """Creator bundle submission awaiting automated security scan and review."""

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    listing_id: str = Field(min_length=1, max_length=128)
    submitter_id: str = Field(min_length=1, max_length=128)
    version: str = Field(min_length=1, max_length=32)
    artifact_hash: str = Field(min_length=16, max_length=128)
    scan_passed: bool = False
    scan_findings: tuple[str, ...] = ()
    reviewer_id: str | None = Field(default=None, max_length=128)
    decision_reason: str | None = Field(default=None, max_length=512)
    status: SubmissionStatus = SubmissionStatus.pending_scan
    submitted_at: UtcDateTime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def _reject_self_review(self) -> Submission:
        if self.reviewer_id and self.reviewer_id == self.submitter_id:
            raise ValueError("Submitter cannot review their own submission.")
        return self


class Review(_StrictContract):
    """Verified installer rating and qualitative review for a listing."""

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    listing_id: str = Field(min_length=1, max_length=128)
    author_id: str = Field(min_length=1, max_length=128)
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=2000)
    verified_install: bool = True
    usage_events: int = Field(default=1, ge=0)
    created_at: UtcDateTime = Field(default_factory=utc_now)


class PayoutStatus(StrEnum):
    """Payout disbursement states with compliance and refund-window holds."""

    pending = "pending"
    approved = "approved"
    paid = "paid"
    held = "held"
    failed = "failed"


class PayoutStatement(_StrictContract):
    """Creator payout summary storing provider refs only (never raw tax IDs)."""

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    creator_id: str = Field(min_length=1, max_length=128)
    period: str = Field(min_length=4, max_length=32)
    gross_amount: Money = Field(ge=Decimal(0))
    platform_fee: Money = Field(ge=Decimal(0))
    refund_holdback: Money = Field(default=Decimal("0.00"), ge=Decimal(0))
    net_amount: Money = Field(ge=Decimal(0))
    currency: str = Field(default="usd", min_length=3, max_length=8)
    approvers: tuple[str, ...] = ()
    kyc_verified: bool = False
    provider_ref: str = Field(default="", max_length=128)
    status: PayoutStatus = PayoutStatus.pending
    created_at: UtcDateTime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def _check_balance_equation(self) -> PayoutStatement:
        expected = self.gross_amount - self.platform_fee - self.refund_holdback
        if expected != self.net_amount:
            raise ValueError("net_amount must equal gross - fee - refund_holdback")
        return self


class PartnerStatus(StrEnum):
    """Reseller / partner account lifecycle status."""

    onboarding = "onboarding"
    active = "active"
    suspended = "suspended"


class PartnerAccount(_StrictContract):
    """Authorized reseller/partner agreement and commission rate."""

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    org_id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=160)
    tier: str = Field(default="silver", min_length=1, max_length=32)
    commission_rate: Decimal = Field(
        default=Decimal("0.15"), ge=Decimal(0), le=Decimal(1)
    )
    status: PartnerStatus = PartnerStatus.onboarding
    contract_ref: str = Field(default="", max_length=128)
    created_at: UtcDateTime = Field(default_factory=utc_now)


class WhiteLabelTheme(_StrictContract):
    """Partner white-label branding and domain verification metadata."""

    partner_id: str = Field(min_length=1, max_length=128)
    brand_name: str = Field(min_length=1, max_length=120)
    logo_url: str = Field(min_length=1, max_length=512)
    primary_hex: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    background_hex: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    text_hex: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    custom_domain: str | None = Field(default=None, max_length=255)
    domain_verified: bool = False
    sender_email: str | None = Field(default=None, max_length=255)
    contrast_ratio: Decimal = Field(default=Decimal("7.0"), ge=Decimal("4.5"))


class QuoteLineItem(_StrictContract):
    """Single commercial quote SKU line item."""

    sku: str = Field(min_length=1, max_length=64)
    description: str = Field(min_length=1, max_length=256)
    qty: int = Field(ge=1)
    unit_price: Money = Field(ge=Decimal(0))
    discount_pct: Decimal = Field(default=Decimal(0), ge=Decimal(0), le=Decimal(100))


class QuoteStatus(StrEnum):
    """Lifecycle states of an enterprise sales quote."""

    draft = "draft"
    sent = "sent"
    accepted = "accepted"
    expired = "expired"
    converted = "converted"


class Quote(_StrictContract):
    """Multi-item enterprise quote convertible to invoice or contract."""

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    org_id: str = Field(min_length=1, max_length=128)
    currency: str = Field(default="usd", min_length=3, max_length=8)
    items: tuple[QuoteLineItem, ...] = Field(min_length=1)
    tax_amount: Money = Field(default=Decimal("0.00"), ge=Decimal(0))
    total_amount: Money = Field(ge=Decimal(0))
    valid_until: UtcDateTime
    status: QuoteStatus = QuoteStatus.draft
    created_at: UtcDateTime = Field(default_factory=utc_now)


class SupportCaseSeverity(StrEnum):
    """Operational severity classification for customer support tickets."""

    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class SupportCaseStatus(StrEnum):
    """Resolution workflow states for customer support tickets."""

    open = "open"
    investigating = "investigating"
    waiting_customer = "waiting_customer"
    resolved = "resolved"
    closed = "closed"


class SupportCase(_StrictContract):
    """Customer support ticket tracked by internal support tooling."""

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    org_id: str = Field(min_length=1, max_length=128)
    user_id: str = Field(min_length=1, max_length=128)
    subject: str = Field(min_length=1, max_length=240)
    severity: SupportCaseSeverity = SupportCaseSeverity.medium
    status: SupportCaseStatus = SupportCaseStatus.open
    assigned_to: str | None = Field(default=None, max_length=128)
    impersonation_session_id: str | None = Field(default=None, max_length=128)
    created_at: UtcDateTime = Field(default_factory=utc_now)


__all__ = [
    "Listing",
    "ListingStatus",
    "ListingType",
    "ListingVisibility",
    "PartnerAccount",
    "PartnerStatus",
    "PayoutStatement",
    "PayoutStatus",
    "PricingModel",
    "Quote",
    "QuoteLineItem",
    "QuoteStatus",
    "Review",
    "Submission",
    "SubmissionStatus",
    "SupportCase",
    "SupportCaseSeverity",
    "SupportCaseStatus",
    "WhiteLabelTheme",
]
