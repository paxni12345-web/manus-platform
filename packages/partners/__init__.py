"""Partners domain package: accounts, sub-orgs, pricing, commissions, white-label."""

from __future__ import annotations

from packages.partners.branding_guard import (
    BrandingCheckResult,
    BrandingDecision,
    screen_white_label_branding,
)
from packages.partners.commissions import (
    CommissionAdjustment,
    CommissionLedger,
    CommissionStatement,
)
from packages.partners.domain_verification import (
    DomainRecord,
    DomainVerificationService,
    InMemoryDnsResolver,
)
from packages.partners.partner_accounts import PartnerAccountStore
from packages.partners.partner_api import PartnerApiGateway
from packages.partners.sub_orgs import SubOrg, SubOrgService
from packages.partners.usage_rollup import (
    OrgUsageRecord,
    PartnerUsageRollup,
    UsageRollupService,
)
from packages.partners.white_label import WhiteLabelService, compute_contrast_ratio
from packages.partners.wholesale_pricing import (
    VolumeTier,
    WholesaleContract,
    calculate_wholesale_total,
)

__all__ = [
    "BrandingCheckResult",
    "BrandingDecision",
    "CommissionAdjustment",
    "CommissionLedger",
    "CommissionStatement",
    "DomainRecord",
    "DomainVerificationService",
    "InMemoryDnsResolver",
    "OrgUsageRecord",
    "PartnerAccountStore",
    "PartnerApiGateway",
    "PartnerUsageRollup",
    "SubOrg",
    "SubOrgService",
    "UsageRollupService",
    "VolumeTier",
    "WhiteLabelService",
    "WholesaleContract",
    "calculate_wholesale_total",
    "compute_contrast_ratio",
    "screen_white_label_branding",
]
