"""Unified LLMClient integrating router, cache, rate limiter, breaker, retry, and usage.

Callers: agent_core runtime/planner/summarizer, evals runner, and integration tests.
Constraints: Exposes chat()/stream(); respects Cost Guard and zero forbidden imports.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from decimal import Decimal

from packages.config.model_catalog import ModelProvider, ModelRole
from packages.config.settings import LLMSettings, Settings
from packages.contracts.llm import LLMRequest, LLMResponse
from packages.contracts.task import TaskMode
from packages.contracts.tool import UsageSink
from packages.llm.base import LLMProvider, StreamEvent
from packages.llm.circuit_breaker import CircuitBreakerRegistry
from packages.llm.fallback_chain import (
    FallbackAttempt,
    FallbackCandidate,
    FallbackChain,
)
from packages.llm.prompt_cache import apply_prompt_cache
from packages.llm.rate_limiter import RateLimiter
from packages.llm.registry import ProviderRegistry, get_default_registry
from packages.llm.retry import RetryPolicy
from packages.llm.router import ModelRouter, get_router
from packages.llm.streaming import StreamAccumulator
from packages.llm.token_counter import TokenCounter
from packages.llm.usage_recorder import UsageRecorder
from packages.observability.cost_tracker import CostTracker
from packages.observability.tracing import start_span


class LLMClient:
    """High-level resilient async LLM gateway for chat() and stream()."""

    def __init__(
        self,
        *,
        registry: ProviderRegistry | None = None,
        router: ModelRouter | None = None,
        settings: LLMSettings | Settings | None = None,
        retry_policy: RetryPolicy | None = None,
        circuit_breakers: CircuitBreakerRegistry | None = None,
        rate_limiter: RateLimiter | None = None,
        fallback_chain: FallbackChain | None = None,
        usage_recorder: UsageRecorder | None = None,
        usage_sink: UsageSink | None = None,
        cost_tracker: CostTracker | None = None,
        token_counter: TokenCounter | None = None,
        check_budget_before_call: bool = True,
        apply_cache: bool = True,
    ) -> None:
        self.registry = registry or get_default_registry()
        self.router = router or get_router(settings=settings)
        self.circuit_breakers = circuit_breakers or CircuitBreakerRegistry()
        self.retry_policy = retry_policy if retry_policy is not None else RetryPolicy()
        self.rate_limiter = rate_limiter
        self.fallback_chain = fallback_chain or FallbackChain(
            registry=self.registry,
            circuit_breakers=self.circuit_breakers,
            retry_policy=self.retry_policy,
        )
        self.token_counter = token_counter or TokenCounter(catalog=self.router.catalog)
        self.usage_recorder = usage_recorder or UsageRecorder(
            usage_sink=usage_sink, cost_tracker=cost_tracker
        )
        self._check_budget = check_budget_before_call
        self._apply_cache = apply_cache
        self._last_attempts: tuple[FallbackAttempt, ...] = ()

    @property
    def last_attempts(self) -> tuple[FallbackAttempt, ...]:
        """Return fallback attempt diagnostics from the most recent chat() call."""
        return self._last_attempts

    def _candidate_for_model(self, model_id: str) -> FallbackCandidate:
        if model_id in self.router.catalog:
            info = self.router.catalog.get(model_id)
            return FallbackCandidate(info.provider.value, info.id)
        prov = "mock" if self.registry.has("mock") else "anthropic"
        return FallbackCandidate(prov, model_id)

    def _infer_provider(self, pref: ModelProvider | str | None) -> str:
        if pref == "openai_compat":
            return "openai-compat"
        if pref is not None:
            return pref.value if isinstance(pref, ModelProvider) else str(pref)
        return "mock" if self.registry.has("mock") else "anthropic"

    def _resolve_chain(
        self,
        request: LLMRequest,
        role: ModelRole | str | None,
        mode: TaskMode | str,
        task_id: str | None,
        rem_budget: Decimal | None,
        pref_prov: ModelProvider | str | None,
        fb_models: Sequence[str] | None,
        cands: Sequence[FallbackCandidate] | None,
        apply_cache: bool | None,
    ) -> tuple[list[FallbackCandidate], bool, int]:
        tracker = self.usage_recorder.cost_tracker
        if task_id and tracker and self._check_budget:
            status = tracker.check_budget(task_id)
            rem_budget = status.remaining_usd if rem_budget is None else rem_budget
        use_cache = self._apply_cache if apply_cache is None else apply_cache
        est_tok = self.token_counter.estimate_request(request)
        if cands is not None:
            return list(cands), use_cache, est_tok

        explicit = request.model if role is None else None
        if explicit and explicit not in self.router.catalog:
            prov = self._infer_provider(pref_prov)
            extras = [self._candidate_for_model(m) for m in (fb_models or ())]
            return [FallbackCandidate(prov, explicit), *extras], use_cache, est_tok

        sel = self.router.select(
            request,
            role=role or ModelRole.executor,
            mode=mode,
            remaining_budget_usd=rem_budget,
            preferred_provider=pref_prov,
            explicit_model=explicit,
        )
        prim = FallbackCandidate(sel.provider, sel.model_id)
        fb_ids = (
            fb_models if fb_models is not None else [m.id for m in sel.fallback_models]
        )
        extras = [self._candidate_for_model(m) for m in fb_ids]
        chain = list(
            {(c.provider_name, c.model_id): c for c in [prim, *extras]}.values()
        )
        return chain, use_cache, est_tok

    async def _prep_provider(
        self, cand: FallbackCandidate, req: LLMRequest, use_cache: bool, est_tokens: int
    ) -> tuple[LLMProvider, LLMRequest]:
        prov = cand.provider or self.registry.get(cand.provider_name)
        final_req = apply_prompt_cache(req, provider=prov) if use_cache else req
        if self.rate_limiter is not None:
            await self.rate_limiter.acquire(cand.provider_name, tokens=est_tokens)
        return prov, final_req

    async def _record(
        self, resp: LLMResponse, task_id: str | None, user_id: str | None, strict: bool
    ) -> None:
        await self.usage_recorder.record_response(
            task_id=task_id or "default",
            user_id=user_id or "system",
            response=resp,
            raise_on_exceeded=strict,
        )

    async def chat(
        self,
        request: LLMRequest,
        *,
        role: ModelRole | str | None = None,
        mode: TaskMode | str = TaskMode.fast,
        task_id: str | None = None,
        user_id: str | None = None,
        remaining_budget_usd: Decimal | None = None,
        preferred_provider: ModelProvider | str | None = None,
        fallback_models: Sequence[str] | None = None,
        candidates: Sequence[FallbackCandidate] | None = None,
        apply_cache: bool | None = None,
        raise_on_budget_exceeded: bool = False,
    ) -> LLMResponse:
        """Execute a routed, rate-limited, cached, fallback-protected chat call."""
        chain, use_cache, est = self._resolve_chain(
            request,
            role,
            mode,
            task_id,
            remaining_budget_usd,
            preferred_provider,
            fallback_models,
            candidates,
            apply_cache,
        )

        async def _call(c: FallbackCandidate, req: LLMRequest) -> LLMResponse:
            prov, final_req = await self._prep_provider(c, req, use_cache, est)
            return await prov.chat(final_req)

        with start_span("llm.chat", attributes={"task_id": task_id or ""}):
            result = await self.fallback_chain.execute(request, chain, call_fn=_call)
        self._last_attempts = result.attempts
        await self._record(result.response, task_id, user_id, raise_on_budget_exceeded)
        return result.response

    async def stream(
        self,
        request: LLMRequest,
        *,
        role: ModelRole | str | None = None,
        mode: TaskMode | str = TaskMode.fast,
        task_id: str | None = None,
        user_id: str | None = None,
        remaining_budget_usd: Decimal | None = None,
        preferred_provider: ModelProvider | str | None = None,
        fallback_models: Sequence[str] | None = None,
        candidates: Sequence[FallbackCandidate] | None = None,
        apply_cache: bool | None = None,
        raise_on_budget_exceeded: bool = False,
    ) -> AsyncIterator[StreamEvent]:
        """Stream StreamEvents with pre-delta failover and usage recording."""
        chain, use_cache, est = self._resolve_chain(
            request,
            role,
            mode,
            task_id,
            remaining_budget_usd,
            preferred_provider,
            fallback_models,
            candidates,
            apply_cache,
        )
        winning_model = chain[0].model_id

        async def _stream_one(
            c: FallbackCandidate, req: LLMRequest
        ) -> AsyncIterator[StreamEvent]:
            nonlocal winning_model
            winning_model = c.model_id
            prov, final_req = await self._prep_provider(c, req, use_cache, est)
            async for ev in prov.stream(final_req):
                yield ev

        acc = StreamAccumulator()
        with start_span("llm.stream", attributes={"task_id": task_id or ""}):
            async for ev in self.fallback_chain.stream(
                request, chain, stream_fn=_stream_one
            ):
                acc.feed(ev)
                yield ev
            resp = acc.build(default_model=winning_model)
            await self._record(resp, task_id, user_id, raise_on_budget_exceeded)


__all__ = ["LLMClient"]
