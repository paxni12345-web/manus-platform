"""Prefix cache planner normalizing tool order and placing stable breakpoints.

Callers: LLM client and unit tests.
Constraints: Reuses packages/llm/prompt_cache.py; respects OrgCachePolicy.
"""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.llm import LLMRequest
from packages.llm.cache.cache_policy import CachePolicyEvaluator, OrgCachePolicy
from packages.llm.prompt_cache import (
    CachePlan,
    apply_prompt_cache,
    plan_cache_breakpoints,
)


@dataclass(frozen=True, slots=True)
class PrefixCachePlan:
    """Normalized request and calculated provider cache plan."""

    request: LLMRequest
    plan: CachePlan
    prefix_hit: bool


class PrefixCachePlanner:
    """Stabilizes prompt prefixes (sorted tools + breakpoints) to boost cache hits."""

    def __init__(self, *, evaluator: CachePolicyEvaluator | None = None) -> None:
        self._evaluator = evaluator or CachePolicyEvaluator()
        self._seen_digests: set[str] = set()

    def prepare(
        self,
        request: LLMRequest,
        *,
        provider: str = "anthropic",
        policy: OrgCachePolicy | None = None,
        tail_uncached_messages: int = 2,
    ) -> PrefixCachePlan:
        """Sort tools deterministically and apply provider cache breakpoints."""
        sorted_tools = sorted(request.tools, key=lambda t: t.name)
        normalized = (
            request.model_copy(update={"tools": sorted_tools})
            if sorted_tools != request.tools
            else request
        )

        if policy is not None and not self._evaluator.evaluate_prefix(policy).allowed:
            cleared = normalized.model_copy(update={"cache_breakpoints": []})
            plan = plan_cache_breakpoints(
                cleared, provider=provider, cache_system=False, cache_tools=False
            )
            return PrefixCachePlan(request=cleared, plan=plan, prefix_hit=False)

        updated = apply_prompt_cache(
            normalized,
            provider=provider,
            tail_uncached_messages=tail_uncached_messages,
        )
        plan = plan_cache_breakpoints(
            updated,
            provider=provider,
            tail_uncached_messages=tail_uncached_messages,
        )
        hit = plan.prefix_digest in self._seen_digests
        self._seen_digests.add(plan.prefix_digest)
        return PrefixCachePlan(request=updated, plan=plan, prefix_hit=hit)


__all__ = ["PrefixCachePlan", "PrefixCachePlanner"]
