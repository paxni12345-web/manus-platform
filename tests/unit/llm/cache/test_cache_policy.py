"""Unit tests for CachePolicyEvaluator."""

from __future__ import annotations

from packages.contracts.llm import LLMMessage, LLMRequest, LLMRole, TextBlock
from packages.llm.cache.cache_policy import CachePolicyEvaluator, OrgCachePolicy


def _req(temp: float = 0.0) -> LLMRequest:
    return LLMRequest(
        model="claude-haiku-4-5",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="hello")])],
        temperature=temp,
    )


def test_org_disallowing_cache_is_never_cached() -> None:
    evaluator = CachePolicyEvaluator()
    policy = OrgCachePolicy(
        org_id="org-no-cache",
        allow_semantic_cache=False,
        allow_prefix_cache=False,
    )
    sem = evaluator.evaluate_semantic(policy, _req())
    assert sem.allowed is False
    assert sem.reason == "org_policy_disabled"

    pref = evaluator.evaluate_prefix(policy)
    assert pref.allowed is False


def test_blocked_step_and_nonzero_temp_rejected() -> None:
    evaluator = CachePolicyEvaluator()
    policy = OrgCachePolicy(
        org_id="org-1",
        blocked_step_kinds=frozenset({"act"}),
    )
    assert evaluator.evaluate_semantic(policy, _req(), step_kind="act").allowed is False
    assert (
        evaluator.evaluate_semantic(
            policy, _req(temp=0.7), step_kind="summarize"
        ).allowed
        is False
    )
    ok = evaluator.evaluate_semantic(policy, _req(), step_kind="summarize")
    assert ok.allowed is True
