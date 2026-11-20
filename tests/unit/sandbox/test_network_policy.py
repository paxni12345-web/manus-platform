"""Unit tests for sandbox egress network policy validation and IP filtering.

Targets: packages/sandbox/network_policy.py validation, compilation, and egress checks.
Invariants: Mandatory private/loopback/metadata CIDRs hold; SSRF targets fail.
"""

from __future__ import annotations

import pytest

from packages.contracts.sandbox import DEFAULT_DENY_CIDRS, NetworkPolicy
from packages.sandbox.network_policy import (
    ProviderNetworkSpec,
    build_provider_network_spec,
    validate_network_policy,
    verify_egress_destination,
)
from packages.sandbox.providers.base import SandboxProviderError

pytestmark = [pytest.mark.unit, pytest.mark.security]


def test_validate_network_policy_rejects_missing_mandatory_cidr() -> None:
    """Dropping mandatory DEFAULT_DENY_CIDR fails closed with SandboxProviderError."""
    incomplete = NetworkPolicy(
        mode="restricted_public",
        deny_cidrs=[c for c in DEFAULT_DENY_CIDRS if c != "169.254.0.0/16"],
    )
    with pytest.raises(SandboxProviderError, match="mandatory CIDR 169.254.0.0/16"):
        validate_network_policy(incomplete)


def test_validate_network_policy_rejects_invalid_cidr() -> None:
    """Malformed CIDR strings raise SandboxProviderError instead of silently passing."""
    bad = NetworkPolicy(mode="restricted_public", deny_cidrs=["not-a-cidr"])
    with pytest.raises(SandboxProviderError, match="Invalid deny CIDR"):
        validate_network_policy(bad)


def test_validate_network_policy_merges_extended_cidrs() -> None:
    """Valid policies retain custom allow_domains and extend with CGNAT/ULA blocks."""
    pol = NetworkPolicy(
        mode="restricted_public",
        allow_domains=["pypi.org"],
        deny_cidrs=list(DEFAULT_DENY_CIDRS),
    )
    validated = validate_network_policy(pol)
    assert "pypi.org" in validated.allow_domains
    assert "100.64.0.0/10" in validated.deny_cidrs
    assert "fc00::/7" in validated.deny_cidrs


def test_build_provider_network_spec_compiles_iptables_and_nftables() -> None:
    """Compile internal_only for mode='none' and firewall rules otherwise."""
    spec_none = build_provider_network_spec(
        NetworkPolicy(mode="none"), provider="docker", network_name="iso_net"
    )
    assert isinstance(spec_none, ProviderNetworkSpec)
    assert spec_none.internal_only is True
    assert spec_none.docker_network_name == "iso_net"

    spec_pub = build_provider_network_spec(
        NetworkPolicy(mode="restricted_public"), provider="docker"
    )
    assert spec_pub.internal_only is False
    assert any("169.254.0.0/16" in rule for rule in spec_pub.iptables_rules)
    assert "10.0.0.0/8" in spec_pub.nftables_rules


@pytest.mark.parametrize(
    "blocked_ip",
    [
        "10.0.0.1",
        "172.16.0.5",
        "192.168.1.1",
        "127.0.0.1",
        "169.254.169.254",
        "100.64.0.10",
        "::1",
        "fc00::1",
        "::ffff:127.0.0.1",
    ],
)
def test_verify_egress_destination_blocks_private_loopback_metadata_and_ula(
    blocked_ip: str,
) -> None:
    """Internal, loopback, metadata, CGNAT, and mapped IPv4 targets fail."""
    with pytest.raises(SandboxProviderError):
        verify_egress_destination(blocked_ip)


def test_verify_egress_destination_allows_public_ip() -> None:
    """Public routable IPs are permitted when policy mode is restricted_public."""
    result = verify_egress_destination("93.184.216.34")
    assert result == {"ip": "93.184.216.34", "allowed": True}
