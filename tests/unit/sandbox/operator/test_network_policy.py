"""Unit tests for K8s and Cilium NetworkPolicy builders."""

from __future__ import annotations

from packages.contracts.sandbox import DEFAULT_DENY_CIDRS
from packages.sandbox.operator.network_policy import (
    DEFAULT_PROXY_PORT,
    build_cilium_network_policy,
    build_k8s_network_policy,
)


def test_build_k8s_network_policy_restricts_egress_to_proxy_and_dns() -> None:
    pol = build_k8s_network_policy("sbx1234567890ab", "manus-sandboxes")
    assert pol["kind"] == "NetworkPolicy"
    assert pol["spec"]["ingress"] == []
    assert pol["spec"]["policyTypes"] == ["Ingress", "Egress"]
    egress = pol["spec"]["egress"]
    assert len(egress) == 2
    assert egress[0]["ports"] == [{"protocol": "TCP", "port": DEFAULT_PROXY_PORT}]
    assert egress[1]["ports"] == [
        {"protocol": "UDP", "port": 53},
        {"protocol": "TCP", "port": 53},
    ]

    no_dns = build_k8s_network_policy(
        "sbx1234567890ab", "manus-sandboxes", allow_dns=False
    )
    assert len(no_dns["spec"]["egress"]) == 1


def test_build_cilium_network_policy_denies_private_and_metadata_cidrs() -> None:
    cilium = build_cilium_network_policy("sbx1234567890ab", "manus-sandboxes")
    assert cilium["kind"] == "CiliumNetworkPolicy"
    assert cilium["spec"]["ingress"] == []
    denied = cilium["spec"]["egressDeny"][0]["toCIDR"]
    for cidr in DEFAULT_DENY_CIDRS:
        assert cidr in denied
