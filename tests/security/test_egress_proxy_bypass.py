"""Security tests for egress proxy bypass attempts (direct IP, secret DNS, IPv6)."""

from __future__ import annotations

import pytest

from packages.sandbox.dns_filter import FilteringDNSResolver, MappingUpstreamResolver
from packages.sandbox.egress_proxy.logging import (
    EgressAuditLogger,
    InMemoryEgressAuditSink,
)
from packages.sandbox.egress_proxy.main import EgressProxyHandler, ProxyRequest
from packages.sandbox.egress_proxy.policy import EgressPolicyEngine, EgressPolicyRule


def _make_handler(
    dns_records: dict[str, list[str]],
) -> tuple[EgressProxyHandler, InMemoryEgressAuditSink]:
    engine = EgressPolicyEngine(
        default_rule=EgressPolicyRule(
            policy_id="allow-public",
            org_id="*",
            allow_all_public=True,
        )
    )
    resolver = FilteringDNSResolver(
        upstream=MappingUpstreamResolver(records=dns_records)
    )
    sink = InMemoryEgressAuditSink()
    audit = EgressAuditLogger(sink=sink)
    return EgressProxyHandler(
        policy_engine=engine, dns_resolver=resolver, audit_logger=audit
    ), sink


@pytest.mark.security
@pytest.mark.parametrize(
    "host",
    [
        "127.0.0.1",
        "10.0.0.1",
        "169.254.169.254",
        "192.168.1.10",
        "::1",
        "fc00::1",
        "fe80::1",
        "::ffff:127.0.0.1",
    ],
)
async def test_egress_proxy_blocks_direct_private_and_ipv6_ips(host: str) -> None:
    """Direct private/loopback/metadata IPv4 and IPv6 literals are always blocked."""
    handler, sink = _make_handler({})
    resp = await handler.handle_request(
        ProxyRequest(
            sandbox_id="sbx_1",
            task_id="task_1",
            org_id="org_1",
            method="CONNECT",
            host=host,
            port=443,
        )
    )
    assert resp.status_code == 403
    assert resp.allowed is False
    assert sink.events[-1].allowed is False


@pytest.mark.security
@pytest.mark.parametrize(
    "host",
    [
        "metadata.google.internal",
        "secret.internal",
        "redis.local",
        "api.manus.svc.cluster.local",
        "rebind.attacker.test",
    ],
)
async def test_egress_proxy_blocks_internal_dns_and_dns_rebinding(host: str) -> None:
    """Internal DNS suffixes and private/IPv6 rebinding targets are blocked."""
    handler, _audit = _make_handler({"rebind.attacker.test": ["10.20.30.40", "::1"]})
    resp = await handler.handle_request(
        ProxyRequest(
            sandbox_id="sbx_1",
            task_id="task_1",
            org_id="org_1",
            method="CONNECT",
            host=host,
            port=443,
        )
    )
    assert resp.status_code == 403
    assert resp.allowed is False


@pytest.mark.security
async def test_egress_proxy_blocks_disallowed_port_and_allows_public_https() -> None:
    """Disallowed ports like 22/6379 are blocked; safe public IP on 443 is allowed."""
    handler, _audit = _make_handler({"api.github.com": ["140.82.121.6"]})
    blocked = await handler.handle_request(
        ProxyRequest("sbx_1", "task_1", "org_1", "CONNECT", "api.github.com", 22)
    )
    assert blocked.status_code == 403

    allowed = await handler.handle_request(
        ProxyRequest("sbx_1", "task_1", "org_1", "CONNECT", "api.github.com", 443)
    )
    assert allowed.status_code == 200
    assert allowed.allowed is True
    assert allowed.resolved_ip == "140.82.121.6"
