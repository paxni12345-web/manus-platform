"""FreeModel Gateway provider adapter with aggressive circuit breaker and cache.

Callers: ProviderRegistry, router, and unit tests.
Constraints: Enforces aggressive CircuitBreaker + TTL cache for free-tier quota
limits; fails over to OpenRouter backup on primary error or open circuit.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any, Final

import httpx

from packages.contracts.llm import LLMRequest, LLMResponse
from packages.llm.base import StreamEvent, unwrap_secret
from packages.llm.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitBreakerOpenError,
)
from packages.llm.errors import LLMError
from packages.llm.providers_ext import (
    OpenAICompatHTTPAdapter,
    ProviderEndpointConfig,
    build_chat_payload,
)
from packages.llm.response_parser import parse_openai_response

DEFAULT_FREEMODEL_BASE_URL: Final[str] = "https://gateway.freemodel.local/v1"
DEFAULT_FREEMODEL_MODEL: Final[str] = "free/llama-3.3-70b"
DEFAULT_OPENROUTER_BACKUP_URL: Final[str] = "https://openrouter.ai/api/v1"
DEFAULT_OPENROUTER_BACKUP_MODEL: Final[str] = "meta-llama/llama-3.3-70b-instruct:free"


@dataclass(slots=True)
class _CacheEntry:
    response: LLMResponse
    expires_at: float


class FreeModelGatewayProvider(OpenAICompatHTTPAdapter):
    """Free-tier gateway adapter with aggressive circuit breaker, cache, and backup."""

    def __init__(
        self,
        *,
        api_key: Any = None,
        base_url: str = DEFAULT_FREEMODEL_BASE_URL,
        default_model: str = DEFAULT_FREEMODEL_MODEL,
        backup_base_url: str | None = DEFAULT_OPENROUTER_BACKUP_URL,
        backup_api_key: Any = None,
        backup_model: str = DEFAULT_OPENROUTER_BACKUP_MODEL,
        cache_ttl_seconds: float = 300.0,
        breaker_config: CircuitBreakerConfig | None = None,
        clock_fn: Callable[[], float] = time.monotonic,
        timeout_seconds: float = 30.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            ProviderEndpointConfig(
                provider_name="freemodel_gateway",
                base_url=base_url,
                default_model=default_model,
                timeout_seconds=timeout_seconds,
                max_context_tokens=131_072,
                supports_tools=True,
                supports_vision=False,
                supports_prompt_cache=False,
            ),
            api_key=api_key,
            http_client=http_client,
        )
        self._backup_base_url = backup_base_url.rstrip("/") if backup_base_url else None
        self._backup_api_key = unwrap_secret(backup_api_key)
        self._backup_model = backup_model
        self._cache_ttl_seconds = max(0.0, cache_ttl_seconds)
        self._clock = clock_fn
        self._cache: dict[str, _CacheEntry] = {}
        self._breaker = CircuitBreaker(
            "freemodel_gateway",
            config=breaker_config
            or CircuitBreakerConfig(
                failure_threshold=2,
                recovery_timeout_seconds=60.0,
                half_open_max_calls=1,
                success_threshold=1,
            ),
            clock_fn=clock_fn,
        )

    @property
    def circuit_breaker(self) -> CircuitBreaker:
        """Return the aggressive circuit breaker guarding free-tier quota."""
        return self._breaker

    def _cache_key(self, request: LLMRequest) -> str:
        raw = request.model_dump_json()
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _get_cached(self, key: str) -> LLMResponse | None:
        if self._cache_ttl_seconds <= 0.0:
            return None
        entry = self._cache.get(key)
        if entry is None:
            return None
        if self._clock() >= entry.expires_at:
            self._cache.pop(key, None)
            return None
        return entry.response

    def _put_cached(self, key: str, response: LLMResponse) -> None:
        if self._cache_ttl_seconds <= 0.0:
            return
        self._cache[key] = _CacheEntry(
            response=response,
            expires_at=self._clock() + self._cache_ttl_seconds,
        )

    async def _call_backup(self, request: LLMRequest) -> LLMResponse:
        if not self._backup_base_url:
            raise CircuitBreakerOpenError(self.name)
        backup_req = request.model_copy(update={"model": self._backup_model})
        payload = build_chat_payload(
            backup_req, default_model=self._backup_model, stream=False
        )
        headers = {"Content-Type": "application/json"}
        if self._backup_api_key:
            headers["Authorization"] = f"Bearer {self._backup_api_key}"
        url = f"{self._backup_base_url}/chat/completions"
        data = await self._post_json(
            url,
            payload,
            headers=headers,
            model=self._backup_model,
            provider_name="openrouter_backup",
        )
        return parse_openai_response(data, model=self._backup_model)

    async def chat(self, request: LLMRequest) -> LLMResponse:
        """Execute chat with TTL cache, aggressive breaker, and OpenRouter backup."""
        cache_key = self._cache_key(request)
        if request.temperature == 0.0 and (cached := self._get_cached(cache_key)):
            return cached

        try:
            self._breaker.acquire_permission()
        except CircuitBreakerOpenError:
            if self._backup_base_url:
                resp = await self._call_backup(request)
                if request.temperature == 0.0:
                    self._put_cached(cache_key, resp)
                return resp
            raise

        try:
            resp = await super().chat(request)
        except LLMError as exc:
            self._breaker.record_failure(exc)
            if self._backup_base_url:
                resp = await self._call_backup(request)
                if request.temperature == 0.0:
                    self._put_cached(cache_key, resp)
                return resp
            raise

        self._breaker.record_success()
        if request.temperature == 0.0:
            self._put_cached(cache_key, resp)
        return resp

    async def stream(self, request: LLMRequest) -> AsyncIterator[StreamEvent]:
        """Stream from FreeModel gateway guarded by circuit breaker."""
        self._breaker.acquire_permission()
        try:
            async for event in super().stream(request):
                yield event
        except LLMError as exc:
            self._breaker.record_failure(exc)
            raise
        self._breaker.record_success()


__all__ = [
    "DEFAULT_FREEMODEL_BASE_URL",
    "DEFAULT_FREEMODEL_MODEL",
    "DEFAULT_OPENROUTER_BACKUP_MODEL",
    "DEFAULT_OPENROUTER_BACKUP_URL",
    "FreeModelGatewayProvider",
]
