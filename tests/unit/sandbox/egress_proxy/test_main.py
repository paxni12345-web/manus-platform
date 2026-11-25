"""Unit tests for EgressProxyHandler non-MITM allowlist and DNS checks."""

from __future__ import annotations

from packages.sandbox.dns_filter import FilteringDNSResolver, MappingUpstreamResolver
from packages.sandbox.egress_proxy.logging import (
    EgressAuditLogger,
    InMemoryEgressAuditSink,
)
from packages.sandbox.egress_proxy.main import EgressProxyHandler, ProxyRequest
from packages.sandbox.egress_proxy.policy import EgressPolicyEngine, EgressPolicyRule


async def test_egress_proxy_blocks_non_allowlisted_and_rebinding_hosts() -> None:
    policy = EgressPolicyEngine()
    policy.set_org_policy(
        EgressPolicyRule(
            policy_id="org-1-rule",
            org_id="org-1",
            allow_domains=("pypi.org", "rebind.test"),
        )
    )
    dns = FilteringDNSResolver(
        upstream=MappingUpstreamResolver(
            records={
                "pypi.org": ["151.101.0.223"],
                "rebind.test": ["127.0.0.1"],
            }
        )
    )
    sink = InMemoryEgressAuditSink()
    handler = EgressProxyHandler(
        policy_engine=policy,
        dns_resolver=dns,
        audit_logger=EgressAuditLogger(sink),
    )

    blocked = await handler.handle_request(
        ProxyRequest(
            sandbox_id="sbx-1",
            task_id="task-1",
            org_id="org-1",
            method="CONNECT",
            host="evil.example.com",
            port=443,
            bytes_sent=128,
        )
    )
    assert blocked.allowed is False
    assert blocked.status_code == 403

    rebind = await handler.handle_request(
        ProxyRequest(
            sandbox_id="sbx-1",
            task_id="task-1",
            org_id="org-1",
            method="CONNECT",
            host="rebind.test",
            port=443,
        )
    )
    assert rebind.allowed is False
    assert rebind.status_code == 403

    allowed = await handler.handle_request(
        ProxyRequest(
            sandbox_id="sbx-1",
            task_id="task-1",
            org_id="org-1",
            method="CONNECT",
            host="pypi.org",
            port=443,
            bytes_sent=64,
        )
    )
    assert allowed.allowed is True
    assert allowed.status_code == 200
    assert allowed.resolved_ip == "151.101.0.223"
    assert len(sink.events) == 3
    assert [e.allowed for e in sink.events] == [False, False, True]
