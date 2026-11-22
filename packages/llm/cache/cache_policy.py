"""Org-level cache policy rules governing semantic and prompt caching.

Callers: packages/llm/cache/semantic_cache.py, prefix_cache_planner.py, and tests.
Constraints: Strictly enforces OrgCachePolicy opt-outs and deterministic/PII guards.
"""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.llm import LLMRequest


@dataclass(frozen=True, slots=True)
class OrgCachePolicy:
    """Organization-level caching permissions and TTL limits."""

    org_id: str
    allow_semantic_cache: bool = True
    allow_prefix_cache: bool = True
    max_ttl_seconds: float = 3600.0
    blocked_step_kinds: frozenset[str] = frozenset()
    require_deterministic: bool = True


@dataclass(frozen=True, slots=True)
class CachePolicyDecision:
    """Result of evaluating whether a request may be cached."""

    allowed: bool
    reason: str
    effective_ttl_seconds: float = 0.0


class CachePolicyEvaluator:
    """Evaluates OrgCachePolicy against request properties."""

    def evaluate_semantic(
        self,
        policy: OrgCachePolicy,
        request: LLMRequest,
        *,
        contains_pii: bool = False,
        step_kind: str = "act",
        requested_ttl_seconds: float | None = None,
    ) -> CachePolicyDecision:
        """Return whether semantic caching is permitted for this request."""
        if not policy.allow_semantic_cache:
            return CachePolicyDecision(False, "org_policy_disabled")
        if contains_pii:
            return CachePolicyDecision(False, "contains_pii")
        if step_kind in policy.blocked_step_kinds:
            return CachePolicyDecision(False, f"blocked_step_kind:{step_kind}")
        if policy.require_deterministic and request.temperature > 0.0:
            return CachePolicyDecision(False, "non_deterministic_temperature")
        ttl = policy.max_ttl_seconds
        if requested_ttl_seconds is not None:
            ttl = min(ttl, max(0.0, requested_ttl_seconds))
        if ttl <= 0.0:
            return CachePolicyDecision(False, "zero_ttl")
        return CachePolicyDecision(True, "allowed", effective_ttl_seconds=ttl)

    def evaluate_prefix(self, policy: OrgCachePolicy) -> CachePolicyDecision:
        """Return whether provider prompt prefix caching is permitted."""
        if not policy.allow_prefix_cache:
            return CachePolicyDecision(False, "org_prefix_cache_disabled")
        return CachePolicyDecision(
            True, "allowed", effective_ttl_seconds=policy.max_ttl_seconds
        )


__all__ = ["CachePolicyDecision", "CachePolicyEvaluator", "OrgCachePolicy"]
