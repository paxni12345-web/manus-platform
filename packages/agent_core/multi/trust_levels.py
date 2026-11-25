"""Trust-tier propagation preventing untrusted subagent data from becoming commands."""

from __future__ import annotations

import re
from dataclasses import dataclass

from packages.contracts.multi import TrustTier

_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"^\s*system\s*:", re.IGNORECASE | re.MULTILINE),
    re.compile(r"execute\s+shell\s+command", re.IGNORECASE),
)

_TIER_RANK: dict[TrustTier, int] = {
    TrustTier.trusted: 2,
    TrustTier.restricted: 1,
    TrustTier.untrusted: 0,
}


@dataclass(frozen=True, slots=True)
class TrustEnvelope:
    """Content wrapped with provenance trust tier and injection detection."""

    content: str
    trust_tier: TrustTier
    source: str
    contains_injection: bool
    executable_as_instruction: bool


class TrustEvaluator:
    """Evaluates and propagates trust tiers across subagent boundaries."""

    @staticmethod
    def combine_tiers(sender_tier: TrustTier, source_tier: TrustTier) -> TrustTier:
        """Return the lowest (most conservative) trust tier."""
        return (
            sender_tier
            if _TIER_RANK[sender_tier] <= _TIER_RANK[source_tier]
            else source_tier
        )

    @classmethod
    def wrap_output(
        cls,
        *,
        content: str,
        sender_tier: TrustTier,
        source_tier: TrustTier,
        source: str,
    ) -> TrustEnvelope:
        """Tag content with propagated trust tier and detect embedded instructions."""
        effective_tier = cls.combine_tiers(sender_tier, source_tier)
        has_injection = any(pat.search(content) for pat in _INJECTION_PATTERNS)
        executable = effective_tier == TrustTier.trusted and not has_injection
        return TrustEnvelope(
            content=content,
            trust_tier=effective_tier,
            source=source,
            contains_injection=has_injection,
            executable_as_instruction=executable,
        )


__all__ = ["TrustEnvelope", "TrustEvaluator"]
