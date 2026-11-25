"""Kubernetes ResourceQuota and LimitRange builders per namespace/org.

Callers: Operator namespace provisioning and admission checks.
Constraints: Pure manifest builders and admission math; zero DB or k8s calls.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class OrgQuotaSpec:
    """Compute and pod-count ceilings for an organization's sandbox namespace."""

    org_id: str
    namespace: str
    max_pods: int = 20
    cpu_cores_limit: float = 32.0
    memory_gb_limit: int = 64
    ephemeral_storage_gb_limit: int = 200
    default_pod_cpu: str = "1"
    default_pod_memory: str = "1Gi"
    max_pod_cpu: str = "8"
    max_pod_memory: str = "16Gi"


def build_resource_quota_manifest(spec: OrgQuotaSpec) -> dict[str, Any]:
    """Build a Kubernetes ResourceQuota manifest for an org namespace."""
    return {
        "apiVersion": "v1",
        "kind": "ResourceQuota",
        "metadata": {
            "name": f"quota-{spec.org_id[:20].lower()}",
            "namespace": spec.namespace,
            "labels": {"manus.ai/org-id": spec.org_id},
        },
        "spec": {
            "hard": {
                "pods": str(spec.max_pods),
                "limits.cpu": str(spec.cpu_cores_limit),
                "limits.memory": f"{spec.memory_gb_limit}Gi",
                "limits.ephemeral-storage": f"{spec.ephemeral_storage_gb_limit}Gi",
            }
        },
    }


def build_limit_range_manifest(spec: OrgQuotaSpec) -> dict[str, Any]:
    """Build a Kubernetes LimitRange manifest enforcing per-container bounds."""
    return {
        "apiVersion": "v1",
        "kind": "LimitRange",
        "metadata": {
            "name": f"limits-{spec.org_id[:20].lower()}",
            "namespace": spec.namespace,
            "labels": {"manus.ai/org-id": spec.org_id},
        },
        "spec": {
            "limits": [
                {
                    "type": "Container",
                    "default": {
                        "cpu": spec.default_pod_cpu,
                        "memory": spec.default_pod_memory,
                    },
                    "defaultRequest": {
                        "cpu": "250m",
                        "memory": "256Mi",
                    },
                    "max": {
                        "cpu": spec.max_pod_cpu,
                        "memory": spec.max_pod_memory,
                    },
                }
            ]
        },
    }


def check_org_admission(
    spec: OrgQuotaSpec,
    *,
    current_pods: int,
    current_cpu_cores: float,
    current_memory_mb: int,
    requested_cpu_cores: float,
    requested_memory_mb: int,
) -> tuple[bool, str]:
    """Check whether a new sandbox Pod fits within the org namespace quota."""
    if current_pods + 1 > spec.max_pods:
        return (False, f"Pod quota exceeded ({current_pods}/{spec.max_pods})")
    if current_cpu_cores + requested_cpu_cores > spec.cpu_cores_limit:
        return (False, "CPU quota exceeded")
    if current_memory_mb + requested_memory_mb > spec.memory_gb_limit * 1024:
        return (False, "Memory quota exceeded")
    return (True, "admitted")


__all__ = [
    "OrgQuotaSpec",
    "build_limit_range_manifest",
    "build_resource_quota_manifest",
    "check_org_admission",
]
