"""Strict zero-data-retention (ZDR) route enforcement.

Callers: LLM router, client, and unit tests.
Constraints: Strictly rejects non-ZDR providers when org requires ZDR (never silent).
"""

from __future__ import annotations

from collections.abc import Sequence

from packages.llm.errors import LLMAuthError
from packages.llm.safety.provider_policy import ProviderSafetyProfile


class ZeroRetentionRequiredError(LLMAuthError):
    """Raised when an org requires zero retention and no compliant route exists."""

    def __init__(self, message: str, *, provider: str) -> None:
        super().__init__(message, provider=provider, status_code=403)


class ZeroRetentionEnforcer:
    """Enforces zero-retention requirements without silent fallback."""

    def validate(
        self,
        profile: ProviderSafetyProfile,
        *,
        require_zero_retention: bool,
    ) -> None:
        """Raise ZeroRetentionRequiredError if ZDR is required and unsupported."""
        if require_zero_retention and not profile.zero_retention:
            raise ZeroRetentionRequiredError(
                f"Provider {profile.provider!r} does not support zero-retention",
                provider=profile.provider,
            )

    def filter_routes(
        self,
        candidates: Sequence[ProviderSafetyProfile],
        *,
        require_zero_retention: bool,
    ) -> list[ProviderSafetyProfile]:
        """Return ZDR-compliant routes or raise ZeroRetentionRequiredError if empty."""
        if not require_zero_retention:
            return list(candidates)
        compliant = [c for c in candidates if c.zero_retention]
        if not compliant:
            first_prov = candidates[0].provider if candidates else "none"
            raise ZeroRetentionRequiredError(
                "No zero-retention provider route available",
                provider=first_prov,
            )
        return compliant


__all__ = ["ZeroRetentionEnforcer", "ZeroRetentionRequiredError"]
