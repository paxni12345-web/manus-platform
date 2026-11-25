"""Unit tests for FilteringDNSResolver anti-rebinding and domain policies."""

from __future__ import annotations

import pytest

from packages.sandbox.dns_filter import (
    DNSFilterError,
    FilteringDNSResolver,
    MappingUpstreamResolver,
    is_safe_public_ip,
)


def test_is_safe_public_ip_rejects_private_loopback_and_invalid() -> None:
    assert is_safe_public_ip("93.184.216.34") is True
    assert is_safe_public_ip("127.0.0.1") is False
    assert is_safe_public_ip("10.0.0.5") is False
    assert is_safe_public_ip("169.254.169.254") is False
    assert is_safe_public_ip("192.168.1.1") is False
    assert is_safe_public_ip("::1") is False
    assert is_safe_public_ip("not-an-ip") is False


async def test_dns_filter_blocks_rebinding_and_dangerous_domains() -> None:
    upstream = MappingUpstreamResolver(
        records={
            "api.github.com": ["140.82.121.6"],
            "rebind.attacker.test": ["127.0.0.1"],
            "private.attacker.test": ["10.20.30.40"],
            "meta.attacker.test": ["169.254.169.254"],
        }
    )
    resolver = FilteringDNSResolver(upstream=upstream)

    ok = await resolver.resolve("api.github.com")
    assert ok.addresses == ("140.82.121.6",)
    assert ok.blocked is False

    for bad_host in (
        "localhost",
        "metadata.google.internal",
        "svc.cluster.local",
        "rebind.attacker.test",
        "private.attacker.test",
        "meta.attacker.test",
        "missing.example.org",
    ):
        with pytest.raises(DNSFilterError):
            await resolver.resolve(bad_host)


async def test_dns_filter_enforces_allowlist() -> None:
    upstream = MappingUpstreamResolver(
        records={
            "pypi.org": ["151.101.0.223"],
            "files.pypi.org": ["151.101.1.223"],
            "evil.com": ["93.184.216.34"],
        }
    )
    resolver = FilteringDNSResolver(upstream=upstream, allow_domains={"*.pypi.org"})
    assert (await resolver.resolve("pypi.org")).addresses == ("151.101.0.223",)
    assert (await resolver.resolve("files.pypi.org")).addresses == ("151.101.1.223",)
    with pytest.raises(DNSFilterError):
        await resolver.resolve("evil.com")
