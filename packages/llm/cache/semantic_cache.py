"""User- and org-isolated semantic cache for deterministic, PII-free LLM steps.

Callers: LLM client, router, and unit tests.
Constraints: Never caches PII or non-deterministic calls; zero cross-user leakage.
"""

from __future__ import annotations

import hashlib
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from packages.contracts.llm import LLMRequest, LLMResponse, TextBlock
from packages.llm.cache.cache_policy import CachePolicyEvaluator, OrgCachePolicy

_PII_PATTERNS: Final[tuple[re.Pattern[str], ...]] = (
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"),
    re.compile(r"\b(?:sk-ant-|sk-|AIza|ghp_)[A-Za-z0-9_-]{12,}\b"),
)


def contains_sensitive_pii(request: LLMRequest) -> bool:
    """Return True if system prompt or text blocks match common PII/secret patterns."""
    texts = [request.system]
    for msg in request.messages:
        for block in msg.content:
            if isinstance(block, TextBlock):
                texts.append(block.text)
    combined = "\n".join(texts)
    return any(pat.search(combined) for pat in _PII_PATTERNS)


def _normalize_text(text: str) -> str:
    return " ".join(text.lower().split())


@dataclass(slots=True)
class _SemanticEntry:
    response: LLMResponse
    expires_at: float


@dataclass(frozen=True, slots=True)
class SemanticCacheStats:
    """Hit/miss/bypass counters for semantic cache observability."""

    hits: int
    misses: int
    bypasses: int
    entries: int


class SemanticCache:
    """In-memory semantic cache partitioned by (org_id, user_id) and model."""

    def __init__(
        self,
        *,
        evaluator: CachePolicyEvaluator | None = None,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self._evaluator = evaluator or CachePolicyEvaluator()
        self._clock = clock_fn
        self._store: dict[str, _SemanticEntry] = {}
        self._hits = 0
        self._misses = 0
        self._bypasses = 0

    def _build_key(self, *, org_id: str, user_id: str, request: LLMRequest) -> str:
        parts = [
            f"org:{org_id}",
            f"user:{user_id}",
            f"model:{request.model}",
            f"sys:{_normalize_text(request.system)}",
        ]
        for msg in request.messages:
            msg_texts = [
                _normalize_text(b.text) for b in msg.content if isinstance(b, TextBlock)
            ]
            parts.append(f"{msg.role.value}:{'|'.join(msg_texts)}")
        raw = "\n".join(parts)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(
        self,
        *,
        org_id: str,
        user_id: str,
        request: LLMRequest,
        policy: OrgCachePolicy | None = None,
        step_kind: str = "act",
    ) -> LLMResponse | None:
        """Look up a cached response if policy and PII checks allow."""
        pol = policy or OrgCachePolicy(org_id=org_id)
        decision = self._evaluator.evaluate_semantic(
            pol,
            request,
            contains_pii=contains_sensitive_pii(request),
            step_kind=step_kind,
        )
        if not decision.allowed:
            self._bypasses += 1
            return None

        key = self._build_key(org_id=org_id, user_id=user_id, request=request)
        entry = self._store.get(key)
        if entry is None:
            self._misses += 1
            return None
        if self._clock() >= entry.expires_at:
            self._store.pop(key, None)
            self._misses += 1
            return None
        self._hits += 1
        return entry.response

    def put(
        self,
        *,
        org_id: str,
        user_id: str,
        request: LLMRequest,
        response: LLMResponse,
        policy: OrgCachePolicy | None = None,
        step_kind: str = "act",
        ttl_seconds: float | None = None,
    ) -> bool:
        """Store response in cache if policy and PII checks allow."""
        pol = policy or OrgCachePolicy(org_id=org_id)
        decision = self._evaluator.evaluate_semantic(
            pol,
            request,
            contains_pii=contains_sensitive_pii(request),
            step_kind=step_kind,
            requested_ttl_seconds=ttl_seconds,
        )
        if not decision.allowed:
            self._bypasses += 1
            return False

        key = self._build_key(org_id=org_id, user_id=user_id, request=request)
        self._store[key] = _SemanticEntry(
            response=response,
            expires_at=self._clock() + decision.effective_ttl_seconds,
        )
        return True

    def stats(self) -> SemanticCacheStats:
        """Return cache hit, miss, bypass, and entry count statistics."""
        return SemanticCacheStats(
            hits=self._hits,
            misses=self._misses,
            bypasses=self._bypasses,
            entries=len(self._store),
        )


__all__ = ["SemanticCache", "SemanticCacheStats", "contains_sensitive_pii"]
