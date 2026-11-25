"""Organization-level outbound domain egress allowlist policy."""

from __future__ import annotations

import ipaddress
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field


class EgressBlockedError(PermissionError):
    """Raised when an outbound request targets a blocked or unlisted domain."""

    def __init__(self, org_id: str, domain: str, reason: str) -> None:
        self.org_id = org_id
        self.domain = domain
        self.reason = reason
        super().__init__(f"Egress to {domain!r} blocked for org={org_id}: {reason}")


class OrgEgressPolicy(BaseModel):
    """Outbound domain allowlist policy for an organization's agents."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    allowed_domains: list[str] = Field(default_factory=list)
    blocked_domains: list[str] = Field(default_factory=list)
    allow_subdomains: bool = True
    block_private_ips: bool = True


class EgressDecision(BaseModel):
    """Result of evaluating an outbound domain or URL against OrgEgressPolicy."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    allowed: bool
    domain: str
    matched_rule: str | None = None
    reason: str


def _normalize_host(target: str) -> str:
    raw = target.strip()
    if "://" in raw:
        parsed = urlparse(raw)
        host = parsed.hostname or ""
    else:
        host = raw.split("/")[0].split(":")[0]
    return host.lower().rstrip(".")


def _matches_pattern(host: str, pattern: str, *, allow_subdomains: bool) -> bool:
    pat = pattern.lower().strip().rstrip(".")
    if not pat:
        return False
    if pat.startswith("*."):
        suffix = pat[2:]
        return host == suffix or host.endswith(f".{suffix}")
    if host == pat:
        return True
    return allow_subdomains and host.endswith(f".{pat}")


def _is_private_ip_literal(host: str) -> bool:
    try:
        ip_obj = ipaddress.ip_address(host)
    except ValueError:
        return False
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
    )


class OrgEgressEnforcer:
    """Enforces per-org domain allowlists for agent egress traffic."""

    def __init__(self) -> None:
        self._policies: dict[str, OrgEgressPolicy] = {}

    def set_policy(self, policy: OrgEgressPolicy) -> None:
        """Register or update the egress policy for an organization."""
        self._policies[policy.org_id] = policy

    def check(self, org_id: str, target: str) -> EgressDecision:
        """Check whether an outbound URL or hostname is allowed."""
        policy = self._policies.get(org_id)
        if policy is None:
            return EgressDecision(
                allowed=False,
                domain=target,
                reason="no egress policy registered for organization",
            )
        host = _normalize_host(target)
        if not host:
            return EgressDecision(
                allowed=False,
                domain=target,
                reason="empty or invalid target host",
            )
        if policy.block_private_ips and _is_private_ip_literal(host):
            return EgressDecision(
                allowed=False,
                domain=host,
                reason="private or reserved IP literals are blocked",
            )
        for blocked in policy.blocked_domains:
            if _matches_pattern(host, blocked, allow_subdomains=True):
                return EgressDecision(
                    allowed=False,
                    domain=host,
                    matched_rule=blocked,
                    reason=f"matched blocked domain rule {blocked!r}",
                )
        for allowed in policy.allowed_domains:
            if _matches_pattern(
                host, allowed, allow_subdomains=policy.allow_subdomains
            ):
                return EgressDecision(
                    allowed=True,
                    domain=host,
                    matched_rule=allowed,
                    reason="matched allowed domain rule",
                )
        return EgressDecision(
            allowed=False,
            domain=host,
            reason="domain not in organization egress allowlist",
        )

    def enforce(self, org_id: str, target: str) -> EgressDecision:
        """Enforce egress policy, raising EgressBlockedError on denial."""
        decision = self.check(org_id, target)
        if not decision.allowed:
            raise EgressBlockedError(org_id, decision.domain, decision.reason)
        return decision
