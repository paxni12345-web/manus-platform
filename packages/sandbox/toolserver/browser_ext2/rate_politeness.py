"""Per-domain rate politeness: request spacing, concurrency caps, robots/ToS.

Callers: browser_ext2 core navigation loop.
Constraints: ADR-003 compliant; deterministic time_fn support for unit tests.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class DomainPolicy:
    """Politeness policy for a target domain."""

    min_interval_seconds: float = 1.0
    max_concurrent: int = 2
    disallowed_paths: tuple[str, ...] = ()
    crawl_delay_seconds: float = 0.0


@dataclass(slots=True)
class _DomainState:
    last_request_at: float = -1e9
    in_flight: int = 0


@dataclass(frozen=True, slots=True)
class AcquireDecision:
    """Result of requesting permission to fetch a URL on a domain."""

    allowed: bool
    wait_seconds: float
    reason: str


def parse_robots_txt(robots_txt: str, user_agent: str = "*") -> DomainPolicy:
    """Parse Disallow and Crawl-delay directives from robots.txt."""
    disallowed: list[str] = []
    crawl_delay = 0.0
    active = False
    ua_lower = user_agent.lower()

    for raw_line in robots_txt.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, val = (part.strip() for part in line.split(":", 1))
        key_l = key.lower()
        if key_l == "user-agent":
            active = val.lower() in {"*", ua_lower}
        elif active and key_l == "disallow" and val:
            disallowed.append(val)
        elif active and key_l == "crawl-delay":
            try:
                crawl_delay = max(crawl_delay, float(val))
            except ValueError:
                pass

    return DomainPolicy(
        min_interval_seconds=max(1.0, crawl_delay),
        disallowed_paths=tuple(disallowed),
        crawl_delay_seconds=crawl_delay,
    )


class RateLimiter:
    """Tracks per-domain request timestamps, concurrency, and robots rules."""

    def __init__(
        self,
        default_policy: DomainPolicy | None = None,
        *,
        time_fn: Callable[[], float] | None = None,
    ) -> None:
        self._default = default_policy or DomainPolicy()
        self._policies: dict[str, DomainPolicy] = {}
        self._state: dict[str, _DomainState] = {}
        self._time_fn = time_fn or (lambda: 0.0)
        self._domain_blocks: dict[str, str] = (
            field(default_factory=dict) if False else {}
        )

    def set_policy(self, domain: str, policy: DomainPolicy) -> None:
        """Configure a custom DomainPolicy for a domain."""
        self._policies[domain.lower()] = policy

    def try_acquire(self, domain: str, path: str = "/") -> AcquireDecision:
        """Check whether a request to domain+path can proceed immediately."""
        dom = domain.lower()
        policy = self._policies.get(dom, self._default)
        for prefix in policy.disallowed_paths:
            if path.startswith(prefix):
                return AcquireDecision(
                    allowed=False,
                    wait_seconds=0.0,
                    reason=f"disallowed_by_robots:{prefix}",
                )

        state = self._state.setdefault(dom, _DomainState())
        if state.in_flight >= policy.max_concurrent:
            return AcquireDecision(
                allowed=False,
                wait_seconds=policy.min_interval_seconds,
                reason="concurrency_cap_reached",
            )

        now = self._time_fn()
        effective_interval = max(
            policy.min_interval_seconds, policy.crawl_delay_seconds
        )
        elapsed = now - state.last_request_at
        if elapsed < effective_interval:
            return AcquireDecision(
                allowed=False,
                wait_seconds=round(effective_interval - elapsed, 4),
                reason="rate_limit_cooldown",
            )

        state.last_request_at = now
        state.in_flight += 1
        return AcquireDecision(allowed=True, wait_seconds=0.0, reason="ok")

    def release(self, domain: str) -> None:
        """Release an in-flight slot for domain."""
        state = self._state.get(domain.lower())
        if state is not None and state.in_flight > 0:
            state.in_flight -= 1
