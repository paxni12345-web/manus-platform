"""Provider data-residency and classification policy enforcement.

Callers: LLM router, safety/zero_retention.py, and unit tests.
Constraints: Strictly raises ProviderPolicyViolationError; never silently falls back.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from packages.llm.errors import LLMAuthError


class DataClassification(StrEnum):
    """Sensitivity tier of payload data sent to an LLM provider."""

    public = "public"
    internal = "internal"
    confidential = "confidential"
    pii = "pii"
    regulated = "regulated"


class ProviderPolicyViolationError(LLMAuthError):
    """Raised when a provider is disallowed by org, region, or data classification."""

    def __init__(self, message: str, *, provider: str) -> None:
        super().__init__(message, provider=provider, status_code=403)


@dataclass(frozen=True, slots=True)
class ProviderSafetyProfile:
    """Static compliance metadata for a single LLM provider."""

    provider: str
    region: str = "us"
    zero_retention: bool = False
    disallowed_classifications: frozenset[DataClassification] = frozenset()


@dataclass(frozen=True, slots=True)
class OrgProviderPolicy:
    """Organization rules governing allowed providers, regions, and data tiers."""

    org_id: str
    allowed_providers: frozenset[str] | None = None
    blocked_providers: frozenset[str] = frozenset()
    allowed_regions: frozenset[str] | None = None
    blocked_classifications_by_provider: dict[str, frozenset[DataClassification]] = (
        field(default_factory=dict)
    )


class ProviderPolicyEnforcer:
    """Validates provider eligibility against OrgProviderPolicy and safety profiles."""

    def validate(
        self,
        profile: ProviderSafetyProfile,
        *,
        data_classification: DataClassification,
        org_policy: OrgProviderPolicy | None = None,
    ) -> None:
        """Raise ProviderPolicyViolationError if provider cannot process data."""
        prov = profile.provider
        if data_classification in profile.disallowed_classifications:
            cls_val = data_classification.value
            raise ProviderPolicyViolationError(
                f"Provider {prov!r} disallows classification {cls_val!r}",
                provider=prov,
            )
        if org_policy is None:
            return
        if prov in org_policy.blocked_providers:
            raise ProviderPolicyViolationError(
                f"Provider {prov!r} is blocked by org {org_policy.org_id!r}",
                provider=prov,
            )
        if (
            org_policy.allowed_providers is not None
            and prov not in org_policy.allowed_providers
        ):
            raise ProviderPolicyViolationError(
                f"Provider {prov!r} is not in org {org_policy.org_id!r} allowlist",
                provider=prov,
            )
        if (
            org_policy.allowed_regions is not None
            and profile.region not in org_policy.allowed_regions
        ):
            raise ProviderPolicyViolationError(
                f"Provider {prov!r} region {profile.region!r} disallowed by org",
                provider=prov,
            )
        org_blocked = org_policy.blocked_classifications_by_provider.get(
            prov, frozenset()
        )
        if data_classification in org_blocked:
            raise ProviderPolicyViolationError(
                f"Org {org_policy.org_id!r} forbids {data_classification.value!r} "
                f"on provider {prov!r}",
                provider=prov,
            )

    def select_allowed(
        self,
        candidates: Sequence[ProviderSafetyProfile],
        *,
        data_classification: DataClassification,
        org_policy: OrgProviderPolicy | None = None,
    ) -> list[ProviderSafetyProfile]:
        """Return compliant candidates or raise ProviderPolicyViolationError if none."""
        allowed: list[ProviderSafetyProfile] = []
        last_err: ProviderPolicyViolationError | None = None
        for profile in candidates:
            try:
                self.validate(
                    profile,
                    data_classification=data_classification,
                    org_policy=org_policy,
                )
                allowed.append(profile)
            except ProviderPolicyViolationError as exc:
                last_err = exc
        if not allowed:
            raise last_err or ProviderPolicyViolationError(
                "No compliant LLM provider available for policy",
                provider="none",
            )
        return allowed


__all__ = [
    "DataClassification",
    "OrgProviderPolicy",
    "ProviderPolicyEnforcer",
    "ProviderPolicyViolationError",
    "ProviderSafetyProfile",
]
