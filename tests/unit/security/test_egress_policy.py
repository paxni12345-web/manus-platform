"""Unit tests for `packages/security/egress_policy.py`.

Validates CIDR deny lists across loopback, RFC1918, link-local/metadata,
CGNAT, IPv6 ULA, IPv4-mapped IPv6, and firewall rule compilation.
"""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.security.egress_policy import (
    build_default_network_policy,
    check_egress_ip,
    compile_iptables_rules,
    compile_nftables_rules,
    is_ip_allowed,
)

pytestmark = [pytest.mark.unit, pytest.mark.security]


@pytest.mark.parametrize(
    "blocked_ip",
    [
        "169.254.169.254",
        "169.254.0.1",
        "100.100.100.200",
        "127.0.0.1",
        "127.10.20.30",
        "10.0.0.1",
        "10.255.255.254",
        "172.16.0.1",
        "172.24.10.5",
        "172.31.255.254",
        "192.168.0.1",
        "192.168.100.50",
        "100.64.0.1",
        "0.0.0.0",  # noqa: S104
        "224.0.0.1",
        "255.255.255.255",
        "::1",
        "::",
        "fc00::1",
        "fd12:3456:789a::1",
        "fd00:ec2::254",
        "fe80::1",
        "::ffff:127.0.0.1",
        "::ffff:169.254.169.254",
        "::ffff:10.0.0.1",
        "not-an-ip",
    ],
)
def test_private_metadata_loopback_and_ula_ips_blocked(blocked_ip: str) -> None:
    """Metadata, loopback, RFC1918, CGNAT, and IPv6 ULA/link-local are denied."""
    policy = build_default_network_policy()
    assert is_ip_allowed(blocked_ip, policy) is False
    with pytest.raises(AppError) as exc_info:
        check_egress_ip(blocked_ip, policy)
    assert exc_info.value.code == ErrorCode.TOOL_POLICY_DENIED


@pytest.mark.parametrize(
    "public_ip",
    [
        "93.184.216.34",
        "1.1.1.1",
        "8.8.8.8",
        "172.15.255.254",
        "172.32.0.1",
        "192.169.1.1",
        "2606:4700:4700::1111",
    ],
)
def test_public_routable_ips_allowed(public_ip: str) -> None:
    """Valid public IPv4 and IPv6 addresses pass restricted_public egress policy."""
    policy = build_default_network_policy()
    assert is_ip_allowed(public_ip, policy) is True
    check_egress_ip(public_ip, policy)


def test_none_mode_denies_all_egress() -> None:
    """When policy mode is 'none', even public IPs are blocked."""
    no_net = build_default_network_policy(mode="none")
    assert is_ip_allowed("93.184.216.34", no_net) is False
    assert any("-j DROP" in rule for rule in compile_iptables_rules(no_net))
    nft = compile_nftables_rules(no_net)
    assert "drop" in nft


def test_firewall_compilation_and_identifier_guard() -> None:
    """Compiled iptables/nftables include metadata drops and reject bad table names."""
    policy = build_default_network_policy()
    ipt = compile_iptables_rules(policy, chain="CUSTOM_OUT")
    assert any("169.254.0.0/16 -j DROP" in line for line in ipt)
    nft = compile_nftables_rules(policy, table="custom_egress")
    assert "table inet custom_egress {" in nft and "fc00::/7" in nft

    with pytest.raises(ValueError):
        compile_iptables_rules(policy, chain="BAD;rm -rf")
