"""Host-side sandbox egress network policy validator and provider rule compiler.

Callers: DockerProvider, FlyProvider, SandboxManager, and sandbox security tests.
Constraints: Enforces ADR-005 blocks on RFC1918, loopback, metadata, and IPv6 ULA.
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from typing import Any

from packages.contracts.sandbox import DEFAULT_DENY_CIDRS, NetworkPolicy
from packages.sandbox.providers.base import SandboxProviderError
from packages.security.egress_policy import (
    EXTENDED_DENY_CIDRS,
    build_default_network_policy,
    check_egress_ip,
    compile_iptables_rules,
    compile_nftables_rules,
    is_ip_allowed,
)


@dataclass(frozen=True, slots=True)
class ProviderNetworkSpec:
    """Compiled egress isolation spec consumed by sandbox provider backends."""

    provider: str
    docker_network_name: str
    internal_only: bool
    deny_cidrs: tuple[str, ...]
    allow_domains: tuple[str, ...]
    iptables_rules: tuple[str, ...]
    nftables_rules: str


def _parse_net(cidr: str) -> ipaddress.IPv4Network | ipaddress.IPv6Network:
    try:
        return ipaddress.ip_network(cidr, strict=False)
    except ValueError as exc:
        raise SandboxProviderError(f"Invalid deny CIDR {cidr!r}: {exc}") from exc


def validate_network_policy(policy: NetworkPolicy) -> NetworkPolicy:
    """Verify policy retains mandatory private/loopback/metadata CIDR denials."""
    if policy.mode == "none":
        return policy
    configured = [_parse_net(c) for c in policy.deny_cidrs]
    for mandatory_raw in DEFAULT_DENY_CIDRS:
        mandatory = _parse_net(mandatory_raw)
        covered = any(
            net.version == mandatory.version and mandatory.subnet_of(net)  # type: ignore[arg-type]
            for net in configured
        )
        if not covered:
            raise SandboxProviderError(
                f"NetworkPolicy must block mandatory CIDR {mandatory_raw}"
            )
    merged = list(dict.fromkeys([*policy.deny_cidrs, *EXTENDED_DENY_CIDRS]))
    return NetworkPolicy(
        mode=policy.mode,
        allow_domains=list(policy.allow_domains),
        deny_cidrs=merged,
    )


def build_provider_network_spec(
    policy: NetworkPolicy | None = None,
    *,
    provider: str = "docker",
    network_name: str = "manus_sandbox_net",
) -> ProviderNetworkSpec:
    """Compile validated NetworkPolicy into provider network & firewall rules."""
    validated = validate_network_policy(policy or build_default_network_policy())
    return ProviderNetworkSpec(
        provider=provider,
        docker_network_name=network_name,
        internal_only=(validated.mode == "none"),
        deny_cidrs=tuple(validated.deny_cidrs),
        allow_domains=tuple(validated.allow_domains),
        iptables_rules=tuple(compile_iptables_rules(validated)),
        nftables_rules=compile_nftables_rules(validated),
    )


def verify_egress_destination(
    ip_str: str, policy: NetworkPolicy | None = None
) -> dict[str, Any]:
    """Validate target IP against policy; raise SandboxProviderError if blocked."""
    active = validate_network_policy(policy or build_default_network_policy())
    try:
        check_egress_ip(ip_str, active)
    except Exception as exc:
        raise SandboxProviderError(str(exc)) from exc
    return {"ip": ip_str, "allowed": is_ip_allowed(ip_str, active)}


__all__ = [
    "ProviderNetworkSpec",
    "build_provider_network_spec",
    "validate_network_policy",
    "verify_egress_destination",
]
