"""Kubernetes NetworkPolicy and CiliumNetworkPolicy builders for sandboxes.

Callers: Operator claim reconciliation and security verification tests.
Constraints: Denies metadata/RFC1918 CIDRs and allows egress only to egress proxy.
"""

from __future__ import annotations

from typing import Any, Final

from packages.contracts.sandbox import DEFAULT_DENY_CIDRS

DEFAULT_PROXY_NAMESPACE: Final[str] = "manus-system"
DEFAULT_PROXY_PORT: Final[int] = 3128


def build_k8s_network_policy(
    sandbox_id: str,
    namespace: str,
    *,
    proxy_namespace: str = DEFAULT_PROXY_NAMESPACE,
    proxy_port: int = DEFAULT_PROXY_PORT,
    allow_dns: bool = True,
) -> dict[str, Any]:
    """Build a strict K8s NetworkPolicy allowing egress only to proxy and DNS."""
    egress_rules: list[dict[str, Any]] = [
        {
            "to": [
                {
                    "namespaceSelector": {
                        "matchLabels": {"kubernetes.io/metadata.name": proxy_namespace}
                    },
                    "podSelector": {
                        "matchLabels": {"app.kubernetes.io/name": "egress-proxy"}
                    },
                }
            ],
            "ports": [{"protocol": "TCP", "port": proxy_port}],
        }
    ]
    if allow_dns:
        egress_rules.append(
            {
                "to": [
                    {
                        "namespaceSelector": {
                            "matchLabels": {
                                "kubernetes.io/metadata.name": "kube-system"
                            }
                        }
                    }
                ],
                "ports": [
                    {"protocol": "UDP", "port": 53},
                    {"protocol": "TCP", "port": 53},
                ],
            }
        )
    return {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "NetworkPolicy",
        "metadata": {
            "name": f"sbx-egress-{sandbox_id[:12].lower()}",
            "namespace": namespace,
            "labels": {"manus.ai/sandbox-id": sandbox_id},
        },
        "spec": {
            "podSelector": {"matchLabels": {"manus.ai/sandbox-id": sandbox_id}},
            "policyTypes": ["Ingress", "Egress"],
            "ingress": [],
            "egress": egress_rules,
        },
    }


def build_cilium_network_policy(
    sandbox_id: str,
    namespace: str,
    *,
    proxy_namespace: str = DEFAULT_PROXY_NAMESPACE,
    proxy_port: int = DEFAULT_PROXY_PORT,
) -> dict[str, Any]:
    """Build a CiliumNetworkPolicy explicitly denying metadata/private CIDRs."""
    deny_cidr_rules = [{"cidr": cidr} for cidr in DEFAULT_DENY_CIDRS]
    return {
        "apiVersion": "cilium.io/v2",
        "kind": "CiliumNetworkPolicy",
        "metadata": {
            "name": f"sbx-cilium-{sandbox_id[:12].lower()}",
            "namespace": namespace,
            "labels": {"manus.ai/sandbox-id": sandbox_id},
        },
        "spec": {
            "endpointSelector": {"matchLabels": {"manus.ai/sandbox-id": sandbox_id}},
            "ingress": [],
            "egressDeny": [{"toCIDR": [r["cidr"] for r in deny_cidr_rules]}],
            "egress": [
                {
                    "toEndpoints": [
                        {
                            "matchLabels": {
                                "k8s:io.kubernetes.pod.namespace": proxy_namespace,
                                "app.kubernetes.io/name": "egress-proxy",
                            }
                        }
                    ],
                    "toPorts": [
                        {"ports": [{"port": str(proxy_port), "protocol": "TCP"}]}
                    ],
                },
                {
                    "toEndpoints": [
                        {
                            "matchLabels": {
                                "k8s:io.kubernetes.pod.namespace": "kube-system",
                                "k8s-app": "kube-dns",
                            }
                        }
                    ],
                    "toPorts": [
                        {
                            "ports": [
                                {"port": "53", "protocol": "UDP"},
                                {"port": "53", "protocol": "TCP"},
                            ]
                        }
                    ],
                },
            ],
        },
    }


__all__ = [
    "DEFAULT_PROXY_NAMESPACE",
    "DEFAULT_PROXY_PORT",
    "build_cilium_network_policy",
    "build_k8s_network_policy",
]
