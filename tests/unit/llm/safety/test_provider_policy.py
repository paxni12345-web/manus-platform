"""Unit tests for ProviderPolicyEnforcer."""

from __future__ import annotations

import pytest

from packages.llm.safety.provider_policy import (
    DataClassification,
    OrgProviderPolicy,
    ProviderPolicyEnforcer,
    ProviderPolicyViolationError,
    ProviderSafetyProfile,
)


def test_disallowed_data_classification_or_region_is_strictly_rejected() -> None:
    enforcer = ProviderPolicyEnforcer()
    openrouter = ProviderSafetyProfile(
        provider="openrouter",
        region="global",
        zero_retention=False,
        disallowed_classifications=frozenset({DataClassification.regulated}),
    )
    groq = ProviderSafetyProfile(
        provider="groq",
        region="us",
        zero_retention=True,
    )
    policy = OrgProviderPolicy(
        org_id="org-eu",
        allowed_regions=frozenset({"eu"}),
        blocked_classifications_by_provider={
            "groq": frozenset({DataClassification.pii}),
        },
    )

    with pytest.raises(ProviderPolicyViolationError):
        enforcer.validate(
            openrouter,
            data_classification=DataClassification.regulated,
            org_policy=policy,
        )

    with pytest.raises(ProviderPolicyViolationError):
        enforcer.select_allowed(
            [openrouter, groq],
            data_classification=DataClassification.pii,
            org_policy=policy,
        )
