"""Per-organization IPv4/IPv6 CIDR allowlist enforcement for API and web access."""

from __future__ import annotations

import ipaddress

from pydantic import BaseModel, ConfigDict

from packages.contracts.enterprise import IpAllowlist

IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network
IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address


class IpAllowlistError(PermissionError):
    """Raised when a client IP address is not permitted by the org allowlist."""

    def __init__(self, org_id: str, client_ip: str, reason: str) -> None:
        self.org_id = org_id
        self.client_ip = client_ip
        self.reason = reason
        super().__init__(f"IP {client_ip!r} denied for org={org_id}: {reason}")


class IpCheckResult(BaseModel):
    """Result of validating a client IP against an organization's allowlist."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    allowed: bool
    client_ip: str
    matched_cidr: str | None = None
    bypassed: bool = False
    reason: str


def parse_cidrs(cidrs: list[str]) -> tuple[IPNetwork, ...]:
    """Parse and validate a list of IPv4 or IPv6 CIDR strings."""
    return tuple(ipaddress.ip_network(c.strip(), strict=False) for c in cidrs)


def extract_client_ip(
    remote_addr: str,
    x_forwarded_for: str | None = None,
    *,
    trust_proxy_headers: bool = False,
) -> str:
    """Resolve the effective client IP, honoring X-Forwarded-For only when trusted."""
    candidate = remote_addr.strip()
    if trust_proxy_headers and x_forwarded_for:
        first_hop = x_forwarded_for.split(",")[0].strip()
        if first_hop:
            candidate = first_hop
    ip_obj: IPAddress = ipaddress.ip_address(candidate)
    return str(ip_obj)


class IpAllowlistValidator:
    """Validates IPv4 and IPv6 client addresses against IpAllowlist contracts."""

    def check(
        self,
        policy: IpAllowlist,
        remote_addr: str,
        x_forwarded_for: str | None = None,
        *,
        recovery_token_valid: bool = False,
    ) -> IpCheckResult:
        """Check whether the client IP is allowed by the organization's policy."""
        try:
            client_ip = extract_client_ip(
                remote_addr,
                x_forwarded_for,
                trust_proxy_headers=policy.trust_proxy_headers,
            )
            ip_obj = ipaddress.ip_address(client_ip)
        except ValueError as exc:
            return IpCheckResult(
                allowed=False,
                client_ip=remote_addr,
                reason=f"invalid client IP address: {exc}",
            )

        networks = parse_cidrs(policy.cidrs)
        for net in networks:
            if ip_obj.version == net.version and ip_obj in net:
                return IpCheckResult(
                    allowed=True,
                    client_ip=client_ip,
                    matched_cidr=str(net),
                    reason="matched allowlist CIDR",
                )

        if policy.recovery_bypass_enabled and recovery_token_valid:
            return IpCheckResult(
                allowed=True,
                client_ip=client_ip,
                bypassed=True,
                reason="allowed via verified recovery bypass",
            )

        return IpCheckResult(
            allowed=False,
            client_ip=client_ip,
            reason="client IP not in organization allowlist",
        )

    def enforce(
        self,
        policy: IpAllowlist,
        remote_addr: str,
        x_forwarded_for: str | None = None,
        *,
        recovery_token_valid: bool = False,
    ) -> IpCheckResult:
        """Enforce the IP allowlist, raising IpAllowlistError on denial."""
        result = self.check(
            policy,
            remote_addr,
            x_forwarded_for,
            recovery_token_valid=recovery_token_valid,
        )
        if not result.allowed:
            raise IpAllowlistError(
                org_id=policy.org_id,
                client_ip=result.client_ip,
                reason=result.reason,
            )
        return result
