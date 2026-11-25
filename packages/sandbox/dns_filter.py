"""Filtering DNS resolver preventing DNS rebinding and dangerous domain access.

Callers: Egress proxy, sandbox network setup, and security unit tests.
Constraints: Pure Python + ipaddress; injectable UpstreamResolver; no live sockets.
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass, field
from typing import Final, Protocol, runtime_checkable

DEFAULT_BLOCKED_DOMAINS: Final[frozenset[str]] = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
        "metadata",
        "169.254.169.254",
    }
)

DEFAULT_BLOCKED_SUFFIXES: Final[tuple[str, ...]] = (
    ".internal",
    ".local",
    ".localhost",
    ".cluster.local",
)


class DNSFilterError(PermissionError):
    """Raised when a DNS query or resolved IP violates anti-rebinding policy."""


@runtime_checkable
class UpstreamResolver(Protocol):
    """Protocol for resolving a hostname to IP address strings."""

    async def resolve(self, hostname: str) -> list[str]:
        """Return resolved IPv4/IPv6 strings for hostname."""
        ...


@dataclass(slots=True)
class MappingUpstreamResolver:
    """Deterministic in-memory DNS resolver for unit tests and offline mode."""

    records: dict[str, list[str]] = field(default_factory=dict)

    async def resolve(self, hostname: str) -> list[str]:
        return list(self.records.get(hostname.lower().rstrip("."), []))


@dataclass(frozen=True, slots=True)
class DNSResolutionResult:
    """Validated DNS resolution result containing only safe public IPs."""

    hostname: str
    addresses: tuple[str, ...]
    blocked: bool = False
    reason: str = ""


def is_safe_public_ip(ip_str: str) -> bool:
    """Return True only if ip_str is a globally routable non-reserved IP."""
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    if (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
    ):
        return False
    return True


def _matches_domain(hostname: str, pattern: str) -> bool:
    host = hostname.lower().rstrip(".")
    pat = pattern.lower().lstrip("*.")
    return host == pat or host.endswith(f".{pat}")


class FilteringDNSResolver:
    """DNS resolver blocking dangerous domains and private/rebinding IPs."""

    def __init__(
        self,
        upstream: UpstreamResolver | None = None,
        *,
        blocked_domains: set[str] | frozenset[str] | None = None,
        blocked_suffixes: tuple[str, ...] = DEFAULT_BLOCKED_SUFFIXES,
        allow_domains: set[str] | frozenset[str] | None = None,
    ) -> None:
        self._upstream: UpstreamResolver = upstream or MappingUpstreamResolver()
        self._blocked_domains = frozenset(
            d.lower().rstrip(".") for d in (blocked_domains or DEFAULT_BLOCKED_DOMAINS)
        )
        self._blocked_suffixes = tuple(s.lower() for s in blocked_suffixes)
        self._allow_domains = (
            frozenset(d.lower().rstrip(".") for d in allow_domains)
            if allow_domains is not None
            else None
        )

    def check_hostname(self, hostname: str) -> None:
        """Validate hostname against blocklist, suffixes, and optional allowlist."""
        host = hostname.strip().lower().rstrip(".")
        if not host:
            raise DNSFilterError("Empty hostname is not allowed")
        if host in self._blocked_domains or any(
            host.endswith(sfx) for sfx in self._blocked_suffixes
        ):
            raise DNSFilterError(f"Blocked hostname: {hostname}")
        if self._allow_domains is not None and not any(
            _matches_domain(host, pat) for pat in self._allow_domains
        ):
            raise DNSFilterError(f"Hostname {hostname} not in DNS allowlist")

    async def resolve(self, hostname: str) -> DNSResolutionResult:
        """Resolve hostname and reject any private/loopback/metadata/rebinding IP."""
        self.check_hostname(hostname)
        host = hostname.strip().lower().rstrip(".")
        raw_ips = await self._upstream.resolve(host)
        if not raw_ips:
            raise DNSFilterError(f"No DNS records resolved for {hostname}")
        safe_ips: list[str] = []
        for ip_str in raw_ips:
            if not is_safe_public_ip(ip_str):
                raise DNSFilterError(
                    f"DNS rebinding blocked: {hostname} resolved to {ip_str}"
                )
            safe_ips.append(ip_str)
        return DNSResolutionResult(hostname=host, addresses=tuple(safe_ips))


__all__ = [
    "DEFAULT_BLOCKED_DOMAINS",
    "DEFAULT_BLOCKED_SUFFIXES",
    "DNSFilterError",
    "DNSResolutionResult",
    "FilteringDNSResolver",
    "MappingUpstreamResolver",
    "UpstreamResolver",
    "is_safe_public_ip",
]
