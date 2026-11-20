"""Redis sliding-window rate-limiting middleware per user, IP, and route.

Callers: apps.api.main, route dependencies, and API middleware unit tests.
Constraints: Emits HTTP 429 ErrorResponse with Retry-After and X-RateLimit-* headers.
"""

from __future__ import annotations

import json
import math
import time
import uuid
from collections.abc import Callable, MutableMapping
from dataclasses import dataclass
from typing import Any, Literal

from apps.api.deps import _state_attr
from apps.api.middleware.error_handler import app_error_to_payload
from apps.api.middleware.request_id import get_current_request_id
from packages.contracts.errors import AppError, ErrorCode

RateScope = Literal["user", "ip", "route"]
EXEMPT_PATHS: frozenset[str] = frozenset({"/healthz", "/readyz"})


@dataclass(frozen=True, slots=True)
class RateLimitRule:
    """Rate limit window configuration for a route bucket."""

    limit: int = 60
    window_seconds: int = 60
    bucket: str = "default"


@dataclass(frozen=True, slots=True)
class RateLimitResult:
    """Computed sliding-window state after recording or rejecting a request."""

    allowed: bool
    limit: int
    remaining: int
    reset_after_seconds: int
    retry_after_seconds: int

    def to_headers(self) -> dict[str, str]:
        """Build standard X-RateLimit-* and Retry-After HTTP headers."""
        headers = {
            "X-RateLimit-Limit": str(self.limit),
            "X-RateLimit-Remaining": str(self.remaining),
            "X-RateLimit-Reset": str(self.reset_after_seconds),
        }
        if not self.allowed:
            headers["Retry-After"] = str(max(1, self.retry_after_seconds))
        return headers


DEFAULT_RULES: dict[str, RateLimitRule] = {
    "auth": RateLimitRule(limit=20, window_seconds=60, bucket="auth"),
    "tasks_write": RateLimitRule(limit=30, window_seconds=60, bucket="tasks_write"),
    "default": RateLimitRule(limit=120, window_seconds=60, bucket="default"),
}


def _rate_limited_error(res: RateLimitResult) -> AppError:
    return AppError(
        ErrorCode.RATE_LIMITED,
        "Rate limit exceeded. Please retry later.",
        details={"retry_after": res.retry_after_seconds, "limit": res.limit},
    )


class SlidingWindowRateLimiter:
    """Sliding-window rate limiter backed by Redis ZSET or in-memory fallback."""

    def __init__(
        self,
        redis_client: Any = None,
        *,
        prefix: str = "manus:rl",
        default_limit: int = 60,
        default_window_seconds: int = 60,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._redis = redis_client
        self._prefix = prefix
        self._limit = default_limit
        self._window = default_window_seconds
        self._clock = clock or time.time
        self._mem: dict[str, list[float]] = {}

    async def check(
        self,
        subject_key: str,
        *,
        limit: int | None = None,
        window_seconds: int | None = None,
        now: float | None = None,
    ) -> RateLimitResult:
        """Record a hit in the sliding window if within limit and return state."""
        lim = limit if limit is not None else self._limit
        win = window_seconds if window_seconds is not None else self._window
        ts = float(now if now is not None else self._clock())
        cutoff = ts - float(win)
        key = f"{self._prefix}:{subject_key}"
        if self._redis is not None:
            return await self._check_redis(key, lim=lim, win=win, ts=ts, cutoff=cutoff)
        return self._check_memory(key, lim=lim, win=win, ts=ts, cutoff=cutoff)

    async def _check_redis(
        self, key: str, *, lim: int, win: int, ts: float, cutoff: float
    ) -> RateLimitResult:
        await self._redis.zremrangebyscore(key, "-inf", cutoff)
        count = int(await self._redis.zcard(key))
        if count >= lim:
            oldest = await self._redis.zrange(key, 0, 0, withscores=True)
            oldest_ts = float(oldest[0][1]) if oldest else ts
            retry = max(1, math.ceil((oldest_ts + win) - ts))
            return RateLimitResult(False, lim, 0, retry, retry)
        member = f"{ts:.6f}:{uuid.uuid4().hex[:8]}"
        await self._redis.zadd(key, {member: ts})
        await self._redis.expire(key, max(1, win + 5))
        return RateLimitResult(True, lim, max(0, lim - (count + 1)), win, 0)

    def _check_memory(
        self, key: str, *, lim: int, win: int, ts: float, cutoff: float
    ) -> RateLimitResult:
        entries = [t for t in self._mem.get(key, ()) if t > cutoff]
        if len(entries) >= lim:
            self._mem[key] = entries
            retry = max(1, math.ceil((entries[0] + win) - ts))
            return RateLimitResult(False, lim, 0, retry, retry)
        entries.append(ts)
        self._mem[key] = entries
        return RateLimitResult(True, lim, max(0, lim - len(entries)), win, 0)

    async def enforce(
        self,
        subject_key: str,
        *,
        limit: int | None = None,
        window_seconds: int | None = None,
        now: float | None = None,
    ) -> RateLimitResult:
        """Check rate limit and raise AppError(RATE_LIMITED) when exceeded."""
        res = await self.check(
            subject_key, limit=limit, window_seconds=window_seconds, now=now
        )
        if not res.allowed:
            raise _rate_limited_error(res)
        return res


def classify_route_bucket(method: str, path: str) -> RateLimitRule:
    """Select the rate-limit rule matching an HTTP method and path."""
    if path.startswith("/v1/auth"):
        return DEFAULT_RULES["auth"]
    if path.startswith("/v1/tasks") and method.upper() in {"POST", "DELETE"}:
        return DEFAULT_RULES["tasks_write"]
    return DEFAULT_RULES["default"]


def resolve_rate_subject(scope: MutableMapping[str, Any]) -> str:
    """Resolve rate-limit key identity from auth state or client IP."""
    st = scope.get("state")
    auth = st.get("auth") if isinstance(st, dict) else getattr(st, "auth", None)
    uid = getattr(auth, "user_id", None) or getattr(auth, "id", None)
    if isinstance(uid, str) and uid:
        return f"user:{uid}"
    for k, v in scope.get("headers") or ():
        if k.decode("latin1").lower() == "x-forwarded-for":
            if first_ip := v.decode("latin1").split(",")[0].strip():
                return f"ip:{first_ip}"
    client = scope.get("client")
    host = client[0] if isinstance(client, tuple | list) and client else "unknown"
    return f"ip:{host}"


class RateLimitMiddleware:
    """ASGI middleware enforcing sliding-window rate limits with Retry-After."""

    def __init__(
        self,
        app: Any,
        *,
        limiter: SlidingWindowRateLimiter | None = None,
        rule_resolver: Callable[[str, str], RateLimitRule] = classify_route_bucket,
    ) -> None:
        self.app, self._limiter, self._rule_resolver = app, limiter, rule_resolver

    def _get_limiter(self, scope: MutableMapping[str, Any]) -> SlidingWindowRateLimiter:
        if self._limiter is None:
            redis = _state_attr(type("Req", (), {"app": scope.get("app")})(), "redis")
            self._limiter = SlidingWindowRateLimiter(redis)
        return self._limiter

    async def __call__(
        self, scope: MutableMapping[str, Any], receive: Any, send: Any
    ) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        path = str(scope.get("path") or "/")
        method = str(scope.get("method") or "GET").upper()
        if method == "OPTIONS" or path in EXEMPT_PATHS:
            await self.app(scope, receive, send)
            return

        rule = self._rule_resolver(method, path)
        subject = f"{rule.bucket}:{resolve_rate_subject(scope)}"
        res = await self._get_limiter(scope).check(
            subject, limit=rule.limit, window_seconds=rule.window_seconds
        )
        rl_hdrs = [
            (k.lower().encode("latin1"), v.encode("latin1"))
            for k, v in res.to_headers().items()
        ]
        if not res.allowed:
            err, rid = _rate_limited_error(res), get_current_request_id()
            status, payload = app_error_to_payload(err, request_id=rid)
            hdrs = [(b"content-type", b"application/json"), *rl_hdrs]
            body = json.dumps(payload).encode("utf-8")
            await send(
                {"type": "http.response.start", "status": status, "headers": hdrs}
            )
            await send({"type": "http.response.body", "body": body})
            return

        async def send_with_headers(msg: dict[str, Any]) -> None:
            if msg.get("type") == "http.response.start":
                msg = {**msg, "headers": [*list(msg.get("headers") or []), *rl_hdrs]}
            await send(msg)

        await self.app(scope, receive, send_with_headers)


__all__ = [
    "DEFAULT_RULES",
    "RateLimitMiddleware",
    "RateLimitResult",
    "RateLimitRule",
    "SlidingWindowRateLimiter",
    "classify_route_bucket",
    "resolve_rate_subject",
]
