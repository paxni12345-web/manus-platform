"""Per-user, per-channel, and per-org sliding-window rate limiter.

Callers: Gateway and outbound queue.
Constraints: Exceeding limit returns polite RateLimitDecision without creating a task.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from dataclasses import dataclass, field

from packages.contracts.channels import ChannelKind


@dataclass(frozen=True, slots=True)
class RateLimitDecision:
    """Result of checking channel rate limits."""

    allowed: bool
    scope: str = ""
    retry_after_s: int = 0
    polite_message: str = ""


@dataclass(slots=True)
class ChannelRateLimiter:
    """In-memory sliding-window rate limiter for user, channel, and org scopes."""

    user_limit: int = 20
    channel_limit: int = 200
    org_limit: int = 500
    window_seconds: int = 60
    _buckets: dict[str, deque[float]] = field(
        default_factory=lambda: defaultdict(deque)
    )

    def check_and_consume(
        self,
        *,
        channel: ChannelKind,
        external_user: str,
        org_id: str = "default",
        now_ts: float | None = None,
    ) -> RateLimitDecision:
        """Check user, channel, and org quotas and consume 1 token if allowed."""
        now = time.monotonic() if now_ts is None else now_ts
        checks = [
            ("user", f"u:{channel.value}:{external_user}", self.user_limit),
            ("channel", f"c:{channel.value}", self.channel_limit),
            ("org", f"o:{org_id}", self.org_limit),
        ]
        for scope, key, limit in checks:
            bucket = self._buckets[key]
            self._prune(bucket, now)
            if len(bucket) >= limit:
                oldest = bucket[0]
                retry_after = max(1, int(self.window_seconds - (now - oldest)))
                return RateLimitDecision(
                    allowed=False,
                    scope=scope,
                    retry_after_s=retry_after,
                    polite_message=(
                        f"Too many messages ({scope} limit reached). "
                        f"Please wait {retry_after}s and try again."
                    ),
                )
        for _, key, _ in checks:
            self._buckets[key].append(now)
        return RateLimitDecision(allowed=True)

    def _prune(self, bucket: deque[float], now: float) -> None:
        cutoff = now - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()


__all__ = ["ChannelRateLimiter", "RateLimitDecision"]
