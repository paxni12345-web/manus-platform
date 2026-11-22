"""Unit tests for SemanticCache PII protection and user isolation."""

from __future__ import annotations

from packages.contracts.llm import (
    LLMMessage,
    LLMRequest,
    LLMResponse,
    LLMRole,
    StopReason,
    TextBlock,
    Usage,
)
from packages.llm.cache.semantic_cache import SemanticCache


def _req(text: str) -> LLMRequest:
    return LLMRequest(
        model="claude-haiku-4-5",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text=text)])],
        temperature=0.0,
    )


def _resp(text: str) -> LLMResponse:
    return LLMResponse(
        content=[TextBlock(text=text)],
        stop_reason=StopReason.end_turn,
        usage=Usage(tokens_in=5, tokens_out=3),
        model="claude-haiku-4-5",
    )


def test_pii_is_never_cached() -> None:
    cache = SemanticCache()
    pii_req = _req("Send receipt to alice@example.com")
    stored = cache.put(
        org_id="org1", user_id="u1", request=pii_req, response=_resp("ok")
    )
    assert stored is False
    assert cache.get(org_id="org1", user_id="u1", request=pii_req) is None


def test_cross_user_isolation() -> None:
    cache = SemanticCache()
    req = _req("What is the capital of Thailand?")
    resp = _resp("Bangkok")
    assert (
        cache.put(org_id="org1", user_id="user_a", request=req, response=resp) is True
    )

    # Same user hits (even with extra whitespace/case)
    hit = cache.get(
        org_id="org1",
        user_id="user_a",
        request=_req("  what IS the capital of thailand? "),
    )
    assert hit is not None
    assert hit == resp

    # Different user or different org misses
    assert cache.get(org_id="org1", user_id="user_b", request=req) is None
    assert cache.get(org_id="org2", user_id="user_a", request=req) is None
