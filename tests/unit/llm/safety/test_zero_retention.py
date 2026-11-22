"""Unit tests for ZeroRetentionEnforcer."""

from __future__ import annotations

import pytest

from packages.llm.safety.provider_policy import ProviderSafetyProfile
from packages.llm.safety.zero_retention import (
    ZeroRetentionEnforcer,
    ZeroRetentionRequiredError,
)


def test_non_zero_retention_provider_is_rejected_not_silent_fallback() -> None:
    enforcer = ZeroRetentionEnforcer()
    non_zdr = ProviderSafetyProfile(provider="openrouter", zero_retention=False)
    zdr = ProviderSafetyProfile(provider="groq", zero_retention=True)

    with pytest.raises(ZeroRetentionRequiredError):
        enforcer.validate(non_zdr, require_zero_retention=True)

    with pytest.raises(ZeroRetentionRequiredError):
        enforcer.filter_routes([non_zdr], require_zero_retention=True)

    allowed = enforcer.filter_routes([non_zdr, zdr], require_zero_retention=True)
    assert [p.provider for p in allowed] == ["groq"]
