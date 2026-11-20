"""SSRF guard with numeric IP decoding, single-resolution DNS pinning, and redirects.

Callers: web_fetch, browser_navigate, and security barrel exports.
Constraints: Blocks RFC1918/loopback/link-local/ULA/metadata hosts and rebinding.
"""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final
from urllib.parse import urljoin, urlsplit

from packages.contracts.errors import AppError, ErrorCode
from packages.security.egress_policy import is_ip_allowed

ResolverFn = Callable[[str, int], Sequence[str]]

BLOCKED_HOSTNAMES: Final[frozenset[str]] = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "ip6-localhost",
        "ip6-loopback",
        "metadata",
        "metadata.google.internal",
        "metadata.goog",
        "metadata.azure.internal",
        "instance-data",
    }
)
BLOCKED_HOSTNAME_SUFFIXES: Final[tuple[str, ...]] = (
    ".localhost",
    ".local",
    ".localdomain",
    ".internal",
    ".home.arpa",
)


@dataclass(frozen=True, slots=True)
class PinnedEndpoint:
    """Validated public URL paired with its single-resolution pinned IP address."""

    url: str
    scheme: str
    hostname: str
    port: int
    pinned_ip: str
    resolved_ips: tuple[str, ...]


def _deny(message: str, *, url: str) -> AppError:
    return AppError(
        ErrorCode.TOOL_POLICY_DENIED,
        message,
        details={"url": url[:200]},
        hint="Only public HTTP/HTTPS URLs resolving to public IPs are allowed.",
    )


def _parse_int_part(part: str) -> int | None:
    if not part:
        return None
    low = part.lower()
    try:
        if low.startswith("0x"):
            return int(low, 16)
        if len(part) > 1 and part.startswith("0"):
            if not all(ch in "01234567" for ch in part):
                return None
            return int(part, 8)
        if not part.isdigit():
            return None
        return int(part, 10)
    except ValueError:
        return None


def parse_ip_literal(host: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    """Parse standard IPv4/IPv6 plus decimal, octal, hex, and shorthand IPv4 aliases."""
    clean = host.strip().strip("[]").split("%", maxsplit=1)[0]
    if not clean:
        return None
    try:
        parsed_ip = ipaddress.ip_address(clean)
        if isinstance(parsed_ip, ipaddress.IPv6Address) and parsed_ip.ipv4_mapped:
            return parsed_ip.ipv4_mapped
        return parsed_ip
    except ValueError:
        pass

    parts = clean.split(".")
    if not (1 <= len(parts) <= 4):
        return None
    nums: list[int] = []
    for part in parts:
        val = _parse_int_part(part)
        if val is None or val < 0:
            return None
        nums.append(val)

    if len(nums) == 1:
        ip_int = nums[0]
        if ip_int > 0xFFFF_FFFF:
            return None
        return ipaddress.IPv4Address(ip_int)
    if any(n > 255 for n in nums[:-1]):
        return None
    tail_limit = (1 << (8 * (5 - len(nums)))) - 1
    if nums[-1] > tail_limit:
        return None
    ip_int = nums[-1]
    for idx, val in enumerate(nums[:-1]):
        ip_int |= val << (8 * (3 - idx))
    return ipaddress.IPv4Address(ip_int)


def default_dns_resolver(hostname: str, port: int) -> list[str]:
    """Resolve hostname via system DNS and return unique IP strings."""
    try:
        infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise AppError(
            ErrorCode.TOOL_POLICY_DENIED,
            f"DNS resolution failed for hostname {hostname!r}",
            details={"hostname": hostname},
        ) from exc
    ips: list[str] = []
    for info in infos:
        addr = str(info[4][0]).split("%", maxsplit=1)[0]
        if addr not in ips:
            ips.append(addr)
    return ips


def validate_url(
    url: str,
    *,
    resolver: ResolverFn | None = None,
    resolve_dns: bool = True,
) -> PinnedEndpoint:
    """Validate URL scheme, block internal/numeric IPs, and pin resolved public IP."""
    if not url or url != url.strip() or any(ord(c) < 32 for c in url):
        raise _deny("URL contains invalid whitespace or control characters", url=url)
    parsed = urlsplit(url)
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        raise _deny(f"Disallowed URL scheme {scheme!r}", url=url)
    if parsed.username is not None or parsed.password is not None:
        raise _deny("URL must not contain embedded userinfo credentials", url=url)
    if not parsed.netloc or not parsed.hostname or "\\" in parsed.netloc:
        raise _deny("URL is missing a valid hostname", url=url)

    hostname = parsed.hostname.lower().rstrip(".")
    port = parsed.port or (443 if scheme == "https" else 80)

    if hostname in BLOCKED_HOSTNAMES or hostname.endswith(BLOCKED_HOSTNAME_SUFFIXES):
        raise _deny(f"Access to internal hostname {hostname!r} is forbidden", url=url)

    if ip_lit := parse_ip_literal(hostname):
        ip_str = str(ip_lit)
        if not is_ip_allowed(ip_str):
            raise _deny(f"Access to non-public IP {ip_str} is forbidden", url=url)
        return PinnedEndpoint(
            url=url,
            scheme=scheme,
            hostname=hostname,
            port=port,
            pinned_ip=ip_str,
            resolved_ips=(ip_str,),
        )

    if not resolve_dns:
        return PinnedEndpoint(
            url=url,
            scheme=scheme,
            hostname=hostname,
            port=port,
            pinned_ip="",
            resolved_ips=(),
        )

    resolve_fn = resolver or default_dns_resolver
    resolved = tuple(resolve_fn(hostname, port))
    if not resolved:
        raise _deny(f"DNS resolution returned no addresses for {hostname!r}", url=url)
    for ip_str in resolved:
        parsed_ip = parse_ip_literal(ip_str)
        canonical = str(parsed_ip) if parsed_ip is not None else ip_str
        if not is_ip_allowed(canonical):
            raise _deny(
                f"Hostname {hostname!r} resolved to blocked IP {canonical}",
                url=url,
            )

    return PinnedEndpoint(
        url=url,
        scheme=scheme,
        hostname=hostname,
        port=port,
        pinned_ip=str(parse_ip_literal(resolved[0]) or resolved[0]),
        resolved_ips=resolved,
    )


def validate_redirect_target(
    current_url: str,
    location: str,
    *,
    resolver: ResolverFn | None = None,
) -> PinnedEndpoint:
    """Resolve a redirect Location header against current_url via SSRF guard."""
    target_url = urljoin(current_url, location)
    return validate_url(target_url, resolver=resolver)


def validate_redirect_chain(
    urls: Sequence[str],
    *,
    resolver: ResolverFn | None = None,
    max_redirects: int = 5,
) -> list[PinnedEndpoint]:
    """Validate every hop in a redirect chain, enforcing a maximum hop count."""
    if not urls:
        raise _deny("Redirect chain must not be empty", url="")
    if len(urls) - 1 > max_redirects:
        raise _deny(
            f"Exceeded maximum redirect hops ({max_redirects})",
            url=urls[-1],
        )
    return [validate_url(hop, resolver=resolver) for hop in urls]


__all__ = [
    "BLOCKED_HOSTNAMES",
    "BLOCKED_HOSTNAME_SUFFIXES",
    "PinnedEndpoint",
    "ResolverFn",
    "default_dns_resolver",
    "parse_ip_literal",
    "validate_redirect_chain",
    "validate_redirect_target",
    "validate_url",
]
