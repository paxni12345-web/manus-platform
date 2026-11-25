"""Non-MITM outbound egress proxy enforcing domain/port allowlists and DNS filter.

Callers: Sandbox egress sidecar/gateway and security tests.
Constraints: Never performs TLS MITM; inspects CONNECT host:port only; logs metadata.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from packages.sandbox.dns_filter import DNSFilterError, FilteringDNSResolver
from packages.sandbox.egress_proxy.logging import EgressAuditLogger
from packages.sandbox.egress_proxy.policy import EgressPolicyEngine, PolicyDecision


@dataclass(frozen=True, slots=True)
class ProxyRequest:
    """Outbound HTTP or HTTPS CONNECT tunnel request from a sandbox."""

    sandbox_id: str
    task_id: str
    org_id: str
    method: str
    host: str
    port: int
    bytes_sent: int = 0


@dataclass(frozen=True, slots=True)
class ProxyResponse:
    """Outcome of handling an outbound proxy request."""

    status_code: int
    allowed: bool
    reason: str
    resolved_ip: str | None = None
    bytes_received: int = 0


@runtime_checkable
class TunnelForwarder(Protocol):
    """Protocol for forwarding allowed HTTP/CONNECT tunnels without TLS MITM."""

    async def forward(self, request: ProxyRequest, resolved_ip: str) -> tuple[int, int]:
        """Forward connection to resolved_ip and return (status_code, bytes_rx)."""
        ...


class _NoopForwarder:
    """Offline tunnel forwarder returning 200 OK for tests without network."""

    async def forward(self, request: ProxyRequest, resolved_ip: str) -> tuple[int, int]:
        _ = (request, resolved_ip)
        return (200, 0)


class EgressProxyHandler:
    """Validates egress policy + DNS anti-rebinding, forwards without MITM, logs."""

    def __init__(
        self,
        *,
        policy_engine: EgressPolicyEngine | None = None,
        dns_resolver: FilteringDNSResolver | None = None,
        audit_logger: EgressAuditLogger | None = None,
        forwarder: TunnelForwarder | None = None,
    ) -> None:
        self.policy_engine = policy_engine or EgressPolicyEngine()
        self.dns_resolver = dns_resolver or FilteringDNSResolver()
        self.audit_logger = audit_logger or EgressAuditLogger()
        self._forwarder: TunnelForwarder = forwarder or _NoopForwarder()

    async def handle_request(self, request: ProxyRequest) -> ProxyResponse:
        """Authorize, DNS-filter, forward (no TLS MITM), and audit-log request."""
        decision: PolicyDecision = self.policy_engine.evaluate(
            org_id=request.org_id,
            task_id=request.task_id,
            host=request.host,
            port=request.port,
            estimated_bytes=request.bytes_sent,
        )
        protocol = "CONNECT" if request.method.upper() == "CONNECT" else "HTTP"
        if not decision.allowed:
            await self.audit_logger.log_connection(
                sandbox_id=request.sandbox_id,
                task_id=request.task_id,
                org_id=request.org_id,
                destination_host=request.host,
                destination_port=request.port,
                protocol=protocol,
                allowed=False,
                bytes_sent=request.bytes_sent,
                reason=decision.reason,
            )
            return ProxyResponse(status_code=403, allowed=False, reason=decision.reason)

        try:
            dns_res = await self.dns_resolver.resolve(request.host)
        except DNSFilterError as exc:
            await self.audit_logger.log_connection(
                sandbox_id=request.sandbox_id,
                task_id=request.task_id,
                org_id=request.org_id,
                destination_host=request.host,
                destination_port=request.port,
                protocol=protocol,
                allowed=False,
                bytes_sent=request.bytes_sent,
                reason=str(exc),
            )
            return ProxyResponse(status_code=403, allowed=False, reason=str(exc))

        target_ip = dns_res.addresses[0]
        status_code, bytes_rx = await self._forwarder.forward(request, target_ip)
        await self.audit_logger.log_connection(
            sandbox_id=request.sandbox_id,
            task_id=request.task_id,
            org_id=request.org_id,
            destination_host=request.host,
            destination_port=request.port,
            protocol=protocol,
            allowed=True,
            bytes_sent=request.bytes_sent,
            bytes_received=bytes_rx,
            reason="allowed",
        )
        return ProxyResponse(
            status_code=status_code,
            allowed=True,
            reason="allowed",
            resolved_ip=target_ip,
            bytes_received=bytes_rx,
        )


__all__ = [
    "EgressProxyHandler",
    "ProxyRequest",
    "ProxyResponse",
    "TunnelForwarder",
]
