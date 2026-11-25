"""Unit tests for IPv4/IPv6 CIDR allowlist enforcement."""

from __future__ import annotations

import pytest

from packages.contracts.enterprise import IpAllowlist
from packages.enterprise.network import IpAllowlistError, IpAllowlistValidator


def test_allows_ipv4_and_ipv6_in_cidr() -> None:
    policy = IpAllowlist(
        org_id="org-1",
        cidrs=["203.0.113.0/24", "2001:db8:abcd::/48"],
    )
    validator = IpAllowlistValidator()
    v4 = validator.enforce(policy, "203.0.113.42")
    v6 = validator.enforce(policy, "2001:db8:abcd:0001::5")
    assert v4.allowed is True
    assert v4.matched_cidr == "203.0.113.0/24"
    assert v6.allowed is True
    assert v6.matched_cidr == "2001:db8:abcd::/48"


def test_denies_ipv4_and_ipv6_outside_allowlist() -> None:
    policy = IpAllowlist(
        org_id="org-1",
        cidrs=["203.0.113.0/24", "2001:db8:abcd::/48"],
    )
    validator = IpAllowlistValidator()
    with pytest.raises(IpAllowlistError):
        validator.enforce(policy, "198.51.100.10")
    with pytest.raises(IpAllowlistError):
        validator.enforce(policy, "2001:db8:ffff::1")


def test_proxy_header_ignored_unless_trusted() -> None:
    policy_untrusted = IpAllowlist(
        org_id="org-1", cidrs=["203.0.113.0/24"], trust_proxy_headers=False
    )
    policy_trusted = IpAllowlist(
        org_id="org-1", cidrs=["203.0.113.0/24"], trust_proxy_headers=True
    )
    validator = IpAllowlistValidator()
    denied = validator.check(
        policy_untrusted, "10.0.0.5", x_forwarded_for="203.0.113.9, 10.0.0.5"
    )
    allowed = validator.check(
        policy_trusted, "10.0.0.5", x_forwarded_for="203.0.113.9, 10.0.0.5"
    )
    assert denied.allowed is False
    assert allowed.allowed is True
    assert allowed.client_ip == "203.0.113.9"


def test_recovery_bypass_only_when_enabled_and_token_valid() -> None:
    policy = IpAllowlist(
        org_id="org-1", cidrs=["203.0.113.0/24"], recovery_bypass_enabled=True
    )
    validator = IpAllowlistValidator()
    res = validator.enforce(policy, "198.51.100.10", recovery_token_valid=True)
    assert res.allowed is True
    assert res.bypassed is True
