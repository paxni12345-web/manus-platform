"""Unit tests for organization AI usage policy acceptance and prohibitions."""

from __future__ import annotations

import pytest

from packages.enterprise.governance import (
    AiUsagePolicy,
    AiUsagePolicyEnforcer,
    AiUsagePolicyError,
)


def test_requires_acceptance_and_blocks_prohibited_categories() -> None:
    enforcer = AiUsagePolicyEnforcer()
    enforcer.set_policy(
        AiUsagePolicy(
            org_id="org-1",
            version=2,
            policy_text="Do not paste customer PII or run malware.",
            prohibited_categories=frozenset({"malware_generation", "doxxing"}),
        )
    )

    with pytest.raises(AiUsagePolicyError, match="must accept AI usage policy v2"):
        enforcer.enforce_usage("org-1", "user-1", category="code_review")

    enforcer.accept_policy("org-1", "user-1", 2)
    enforcer.enforce_usage("org-1", "user-1", category="code_review")

    with pytest.raises(AiUsagePolicyError, match="prohibited"):
        enforcer.enforce_usage("org-1", "user-1", category="malware_generation")
