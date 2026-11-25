"""Per-task and per-org egress proxy policy loader and rate-limit evaluator.

Callers: Egress proxy main handler and sandbox security tests.
Constraints: Pure policy evaluation + token bucket; zero DB or payload access.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Final

DEFAULT_ALLOWED_PORTS: Final[frozenset[int]] = frozenset({80, 443})


@dataclass(frozen=True, slots=True)
class EgressPolicyRule:
    """Egress allow/deny and rate-limit configuration for a task or org."""

    policy_id: str
    org_id: str
    task_id: str | None = None
    allow_domains: tuple[str, ...] = ()
    deny_domains: tuple[str, ...] = ()
    allowed_ports: frozenset[int] = DEFAULT_ALLOWED_PORTS
    requests_per_minute: int = 120
    max_bytes_per_minute: int = 50 * 1024 * 1024
    allow_all_public: bool = False


@dataclass(frozen=True, slots=True)
class PolicyDecision:
    """Outcome of evaluating an outbound proxy request against EgressPolicyRule."""

    allowed: bool
    reason: str
    policy_id: str


@dataclass(slots=True)
class _RateBucket:
    """Sliding 60-second window counters for requests and bytes."""

    window_start: float
    requests: int = 0
    bytes_used: int = 0


def _match_domain(host: str, pattern: str) -> bool:
    h = host.strip().lower().rstrip(".")
    p = pattern.strip().lower().rstrip(".")
    if p.startswith("*."):
        suffix = p[1:]
        return h == p[2:] or h.endswith(suffix)
    return h == p


class EgressPolicyEngine:
    """Loads per-org/per-task policies and enforces domain, port, and rate rules."""

    def __init__(self, default_rule: EgressPolicyRule | None = None) -> None:
        self._default_rule = default_rule or EgressPolicyRule(
            policy_id="default",
            org_id="*",
        )
        self._org_rules: dict[str, EgressPolicyRule] = {}
        self._task_rules: dict[str, EgressPolicyRule] = {}
        self._buckets: dict[str, _RateBucket] = {}

    def set_org_policy(self, rule: EgressPolicyRule) -> None:
        """Register or replace an organization-level egress policy."""
        self._org_rules[rule.org_id] = rule

    def set_task_policy(self, rule: EgressPolicyRule) -> None:
        """Register or replace a task-specific egress policy override."""
        if not rule.task_id:
            raise ValueError("Task policy must specify task_id")
        self._task_rules[rule.task_id] = rule

    def resolve_policy(
        self, org_id: str, task_id: str | None = None
    ) -> EgressPolicyRule:
        """Return task override if present, else org policy, else default."""
        if task_id and task_id in self._task_rules:
            return self._task_rules[task_id]
        if org_id in self._org_rules:
            return self._org_rules[org_id]
        return self._default_rule

    def evaluate(
        self,
        *,
        org_id: str,
        task_id: str | None,
        host: str,
        port: int,
        estimated_bytes: int = 0,
        now: float | None = None,
    ) -> PolicyDecision:
        """Evaluate domain allow/deny, port allowlist, and rate limits."""
        rule = self.resolve_policy(org_id, task_id)
        if port not in rule.allowed_ports:
            return PolicyDecision(
                allowed=False,
                reason=f"Port {port} not in allowed_ports",
                policy_id=rule.policy_id,
            )

        clean_host = host.strip().lower().rstrip(".")
        if any(_match_domain(clean_host, pat) for pat in rule.deny_domains):
            return PolicyDecision(
                allowed=False,
                reason=f"Domain {clean_host} explicitly denied",
                policy_id=rule.policy_id,
            )

        if not rule.allow_all_public:
            if not any(_match_domain(clean_host, pat) for pat in rule.allow_domains):
                return PolicyDecision(
                    allowed=False,
                    reason=f"Domain {clean_host} not in allowlist",
                    policy_id=rule.policy_id,
                )

        ts = now if now is not None else time.monotonic()
        bucket_key = f"{org_id}:{task_id or '*'}"
        bucket = self._buckets.get(bucket_key)
        if bucket is None or (ts - bucket.window_start) >= 60.0:
            bucket = _RateBucket(window_start=ts)
            self._buckets[bucket_key] = bucket

        if bucket.requests + 1 > rule.requests_per_minute:
            return PolicyDecision(
                allowed=False,
                reason="Request rate limit exceeded",
                policy_id=rule.policy_id,
            )
        if bucket.bytes_used + max(0, estimated_bytes) > rule.max_bytes_per_minute:
            return PolicyDecision(
                allowed=False,
                reason="Bandwidth rate limit exceeded",
                policy_id=rule.policy_id,
            )

        bucket.requests += 1
        bucket.bytes_used += max(0, estimated_bytes)
        return PolicyDecision(
            allowed=True,
            reason="allowed",
            policy_id=rule.policy_id,
        )


__all__ = [
    "DEFAULT_ALLOWED_PORTS",
    "EgressPolicyEngine",
    "EgressPolicyRule",
    "PolicyDecision",
]
