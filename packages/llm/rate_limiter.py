"""Dual RPM/TPM token-bucket rate limiter backed by Redis or local memory.

Callers: packages/llm/client.py and unit/integration rate limiter tests.
Constraints: Uses optimistic Redis WATCH/MULTI/EXEC (fakeredis compatible); async-safe.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from packages.llm.errors import LLMRateLimitedError


class RateLimitConfig(BaseModel):
    """Per-provider/key request and token bucket capacities per minute."""

    model_config = ConfigDict(frozen=True)

    rpm: int = Field(default=60, ge=1)
    tpm: int = Field(default=100_000, ge=1)
    wait_timeout_seconds: float = Field(default=10.0, ge=0.0)
    key_prefix: str = "llm:ratelimit:"


@dataclass(frozen=True, slots=True)
class RateLimitDecision:
    """Result of probing or consuming tokens from an RPM/TPM bucket."""

    allowed: bool
    wait_seconds: float
    remaining_requests: float
    remaining_tokens: float


@dataclass(slots=True)
class _BucketState:
    req_tokens: float
    tok_tokens: float
    updated_at: float


def _step_bucket(
    state: _BucketState,
    now: float,
    cfg: RateLimitConfig,
    tokens: int,
) -> tuple[_BucketState, RateLimitDecision]:
    elapsed = max(0.0, now - state.updated_at)
    req_rate = cfg.rpm / 60.0
    tok_rate = cfg.tpm / 60.0
    req_avail = min(float(cfg.rpm), state.req_tokens + elapsed * req_rate)
    tok_avail = min(float(cfg.tpm), state.tok_tokens + elapsed * tok_rate)
    need_tok = float(max(0, tokens))

    if need_tok > float(cfg.tpm):
        wait_s = (need_tok - tok_avail) / tok_rate if tok_rate > 0 else 60.0
        return (
            _BucketState(req_avail, tok_avail, now),
            RateLimitDecision(False, wait_s, req_avail, tok_avail),
        )

    if req_avail >= 1.0 and tok_avail >= need_tok:
        req_after = req_avail - 1.0
        tok_after = tok_avail - need_tok
        return (
            _BucketState(req_after, tok_after, now),
            RateLimitDecision(True, 0.0, req_after, tok_after),
        )

    req_wait = (1.0 - req_avail) / req_rate if req_avail < 1.0 else 0.0
    tok_wait = (need_tok - tok_avail) / tok_rate if tok_avail < need_tok else 0.0
    wait_s = max(req_wait, tok_wait, 0.001)
    return (
        _BucketState(req_avail, tok_avail, now),
        RateLimitDecision(False, wait_s, req_avail, tok_avail),
    )


def _decode_hash(
    raw: Mapping[Any, Any], cfg: RateLimitConfig, now: float
) -> _BucketState:
    def _get_float(field: str, default: float) -> float:
        val = raw.get(field) if field in raw else raw.get(field.encode())
        return default if val is None else float(val)

    if not raw:
        return _BucketState(float(cfg.rpm), float(cfg.tpm), now)
    return _BucketState(
        req_tokens=_get_float("req", float(cfg.rpm)),
        tok_tokens=_get_float("tok", float(cfg.tpm)),
        updated_at=_get_float("ts", now),
    )


class RateLimiter:
    """Async RPM/TPM token-bucket limiter supporting Redis and in-memory backends."""

    def __init__(
        self,
        *,
        default_config: RateLimitConfig | None = None,
        provider_configs: Mapping[str, RateLimitConfig] | None = None,
        redis_client: Any | None = None,
        clock_fn: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], Awaitable[object]] = asyncio.sleep,
    ) -> None:
        self._default_cfg = default_config or RateLimitConfig()
        self._configs = dict(provider_configs or {})
        self._redis = redis_client
        self._clock = clock_fn
        self._sleep = sleep_fn
        self._lock = asyncio.Lock()
        self._buckets: dict[str, _BucketState] = {}

    def config_for(self, key: str) -> RateLimitConfig:
        """Return RateLimitConfig for bucket key (falling back to provider prefix)."""
        if key in self._configs:
            return self._configs[key]
        provider = key.split(":", 1)[0]
        return self._configs.get(provider, self._default_cfg)

    async def _try_memory(
        self, key: str, tokens: int, cfg: RateLimitConfig
    ) -> RateLimitDecision:
        async with self._lock:
            now = self._clock()
            cur = self._buckets.get(key) or _BucketState(
                float(cfg.rpm), float(cfg.tpm), now
            )
            nxt, decision = _step_bucket(cur, now, cfg, tokens)
            self._buckets[key] = nxt
            return decision

    async def _try_redis(
        self, redis_client: Any, key: str, tokens: int, cfg: RateLimitConfig
    ) -> RateLimitDecision:
        rkey = f"{cfg.key_prefix}{key}"
        for _ in range(16):
            async with redis_client.pipeline(transaction=True) as pipe:
                try:
                    await pipe.watch(rkey)
                    raw = await pipe.hgetall(rkey)
                    now = self._clock()
                    cur = _decode_hash(raw, cfg, now)
                    nxt, decision = _step_bucket(cur, now, cfg, tokens)
                    pipe.multi()
                    pipe.hset(
                        rkey,
                        mapping={
                            "req": f"{nxt.req_tokens:.6f}",
                            "tok": f"{nxt.tok_tokens:.6f}",
                            "ts": f"{nxt.updated_at:.6f}",
                        },
                    )
                    pipe.expire(rkey, 120)
                    await pipe.execute()
                    return decision
                except Exception as exc:
                    if type(exc).__name__ == "WatchError":
                        continue
                    raise
        raise LLMRateLimitedError(
            f"Rate limit contention on key {key!r}",
            provider=key.split(":", 1)[0],
            retry_after=0.05,
        )

    async def try_acquire(self, key: str, *, tokens: int = 0) -> RateLimitDecision:
        """Attempt non-blocking bucket acquisition for key and estimated tokens."""
        if tokens < 0:
            raise ValueError("tokens must be non-negative")
        cfg = self.config_for(key)
        if self._redis is not None:
            return await self._try_redis(self._redis, key, tokens, cfg)
        return await self._try_memory(key, tokens, cfg)

    async def acquire(
        self,
        key: str,
        *,
        tokens: int = 0,
        wait: bool = True,
        max_wait_seconds: float | None = None,
    ) -> RateLimitDecision:
        """Consume RPM/TPM capacity or sleep until available / raise rate limit."""
        cfg = self.config_for(key)
        budget = (
            cfg.wait_timeout_seconds if max_wait_seconds is None else max_wait_seconds
        )
        provider = key.split(":", 1)[0]
        if tokens > cfg.tpm:
            raise LLMRateLimitedError(
                f"Request token count {tokens} exceeds TPM limit {cfg.tpm}",
                provider=provider,
                retry_after=1.0,
            )

        started = self._clock()
        while True:
            decision = await self.try_acquire(key, tokens=tokens)
            if decision.allowed:
                return decision
            elapsed = max(0.0, self._clock() - started)
            remaining_budget = budget - elapsed
            if not wait or decision.wait_seconds > remaining_budget:
                raise LLMRateLimitedError(
                    f"Rate limit exceeded for {key!r}",
                    provider=provider,
                    retry_after=round(decision.wait_seconds, 4),
                )
            await self._sleep(decision.wait_seconds)


__all__ = [
    "RateLimitConfig",
    "RateLimitDecision",
    "RateLimiter",
]
