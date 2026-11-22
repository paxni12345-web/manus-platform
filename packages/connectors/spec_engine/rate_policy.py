"""Spec-driven per-account rate limiting with live response header updates.

Callers: SpecConnector tool execution.
Constraints: Token bucket per (provider, account_id), safe under concurrent tasks.
"""

from __future__ import annotations

from packages.connectors.rate_limiter import ConnectorRateLimiter
from packages.connectors.spec_engine.schema import SpecRateLimitConfig


class SpecRatePolicy:
    """Coordinates spec rate_limit config and live HTTP Retry-After headers."""

    def __init__(self, config: SpecRateLimitConfig | None = None) -> None:
        cfg = config or SpecRateLimitConfig()
        self._config = cfg
        self._limiter = ConnectorRateLimiter(
            capacity=float(cfg.burst),
            refill_per_second=cfg.requests_per_second,
        )

    async def acquire(self, provider: str, account_id: str) -> None:
        """Consume one rate-limit token or raise RateLimitedError."""
        await self._limiter.acquire(provider, account_id)

    async def update_from_headers(
        self,
        provider: str,
        account_id: str,
        headers: dict[str, str],
    ) -> None:
        """Update backoff state from upstream Retry-After or RateLimit headers."""
        norm = {k.lower(): v for k, v in headers.items()}
        retry_key = self._config.retry_after_header.lower()
        retry_val = norm.get(retry_key) or norm.get("retry-after")
        if retry_val is not None:
            try:
                seconds = float(retry_val.strip())
            except ValueError:
                seconds = 0.0
            if seconds > 0:
                await self._limiter.set_retry_after(provider, account_id, seconds)
                return

        remaining = norm.get("x-ratelimit-remaining")
        reset = norm.get("x-ratelimit-reset") or norm.get("ratelimit-reset")
        if remaining is not None and remaining.strip() == "0" and reset is not None:
            try:
                cooldown = max(0.0, float(reset.strip()))
            except ValueError:
                cooldown = 1.0
            if cooldown > 0 and cooldown <= 3600:
                await self._limiter.set_retry_after(provider, account_id, cooldown)


__all__ = ["SpecRatePolicy"]
