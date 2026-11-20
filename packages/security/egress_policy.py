"""Sandbox egress network policy checks and iptables/nftables rule compilation.

Callers: Sandbox DockerProvider/network_policy, ssrf_guard, and security exports.
Constraints: Blocks RFC1918, loopback, link-local/metadata, CGNAT, and IPv6 ULA.
"""

from __future__ import annotations

import ipaddress
import re
from typing import Final, Literal

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.sandbox import DEFAULT_DENY_CIDRS, NetworkPolicy

EXTENDED_DENY_CIDRS: Final[tuple[str, ...]] = (
    *DEFAULT_DENY_CIDRS,
    "0.0.0.0/8",
    "100.64.0.0/10",
    "224.0.0.0/4",
    "240.0.0.0/4",
    "::/128",
    "::ffff:0:0/96",
    "ff00::/8",
)

_CHAIN_RE: Final[re.Pattern[str]] = re.compile(r"^[A-Za-z0-9_]{1,28}$")
IpNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network
IpAddress = ipaddress.IPv4Address | ipaddress.IPv6Address


def build_default_network_policy(
    *,
    mode: Literal["restricted_public", "none"] = "restricted_public",
    allow_domains: list[str] | None = None,
) -> NetworkPolicy:
    """Create a hardened NetworkPolicy denying private, loopback, and metadata nets."""
    return NetworkPolicy(
        mode=mode,
        allow_domains=list(allow_domains) if allow_domains else [],
        deny_cidrs=list(EXTENDED_DENY_CIDRS),
    )


def _compile_networks(cidrs: list[str]) -> list[IpNetwork]:
    nets: list[IpNetwork] = []
    for raw in cidrs:
        nets.append(ipaddress.ip_network(raw, strict=False))
    return nets


def is_ip_allowed(ip_str: str, policy: NetworkPolicy | None = None) -> bool:
    """Return True if ip_str is a globally routable public IP allowed by policy."""
    active = policy or build_default_network_policy()
    if active.mode == "none":
        return False
    try:
        parsed: IpAddress = ipaddress.ip_address(ip_str.strip("[]"))
    except ValueError:
        return False

    if isinstance(parsed, ipaddress.IPv6Address) and parsed.ipv4_mapped is not None:
        return is_ip_allowed(str(parsed.ipv4_mapped), active)

    if not parsed.is_global or parsed.is_multicast or parsed.is_unspecified:
        return False

    for net in _compile_networks(active.deny_cidrs):
        if parsed.version == net.version and parsed in net:
            return False
    return True


def check_egress_ip(ip_str: str, policy: NetworkPolicy | None = None) -> None:
    """Raise AppError(TOOL_POLICY_DENIED) if ip_str violates sandbox egress policy."""
    if not is_ip_allowed(ip_str, policy):
        raise AppError(
            ErrorCode.TOOL_POLICY_DENIED,
            f"Egress connection to {ip_str!r} is blocked by sandbox network policy",
            details={"ip": ip_str},
            hint="Only public internet IP addresses are permitted.",
        )


def _validate_identifier(name: str) -> str:
    if not _CHAIN_RE.match(name):
        raise ValueError(f"Invalid firewall chain/table identifier: {name!r}")
    return name


def compile_iptables_rules(
    policy: NetworkPolicy,
    *,
    chain: str = "SANDBOX_EGRESS",
) -> list[str]:
    """Compile NetworkPolicy into iptables/ip6tables CLI rules for container egress."""
    safe_chain = _validate_identifier(chain)
    rules: list[str] = [
        f"iptables -N {safe_chain}",
        f"ip6tables -N {safe_chain}",
        f"iptables -F {safe_chain}",
        f"ip6tables -F {safe_chain}",
    ]
    if policy.mode == "none":
        rules.extend(
            [
                f"iptables -A {safe_chain} -j DROP",
                f"ip6tables -A {safe_chain} -j DROP",
            ]
        )
        return rules

    ct_prefix = f"-A {safe_chain} -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT"
    rules.extend([f"iptables {ct_prefix}", f"ip6tables {ct_prefix}"])
    for net in _compile_networks(policy.deny_cidrs):
        cmd = "iptables" if net.version == 4 else "ip6tables"
        rules.append(f"{cmd} -A {safe_chain} -d {net.with_prefixlen} -j DROP")

    rules.extend(
        [
            f"iptables -A {safe_chain} -j ACCEPT",
            f"ip6tables -A {safe_chain} -j ACCEPT",
        ]
    )
    return rules


def compile_nftables_rules(
    policy: NetworkPolicy,
    *,
    table: str = "sandbox_egress",
) -> str:
    """Compile NetworkPolicy into an nftables ruleset string."""
    safe_table = _validate_identifier(table)
    v4_cidrs = [
        net.with_prefixlen
        for net in _compile_networks(policy.deny_cidrs)
        if net.version == 4
    ]
    v6_cidrs = [
        net.with_prefixlen
        for net in _compile_networks(policy.deny_cidrs)
        if net.version == 6
    ]
    lines = [
        f"table inet {safe_table} {{",
        "  chain output {",
        "    type filter hook output priority 0; policy accept;",
    ]
    if policy.mode == "none":
        lines.append("    drop")
    else:
        lines.append("    ct state established,related accept")
        if v4_cidrs:
            lines.append(f"    ip daddr {{ {', '.join(v4_cidrs)} }} drop")
        if v6_cidrs:
            lines.append(f"    ip6 daddr {{ {', '.join(v6_cidrs)} }} drop")
    lines.extend(["  }", "}"])
    return "\n".join(lines)


__all__ = [
    "EXTENDED_DENY_CIDRS",
    "build_default_network_policy",
    "check_egress_ip",
    "compile_iptables_rules",
    "compile_nftables_rules",
    "is_ip_allowed",
]
