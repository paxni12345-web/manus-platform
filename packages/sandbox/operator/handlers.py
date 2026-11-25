"""Pure-Python operator handler registry reconciling SandboxClaim -> Pod + TTL.

Callers: Operator main runner and operator unit tests.
Constraints: Zero static `import kopf`; uses pure-Python dataclasses & protocols.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol, runtime_checkable

from packages.contracts.sandbox import ResourceLimits, SandboxSpec
from packages.sandbox.operator.metrics import OperatorMetrics
from packages.sandbox.operator.network_policy import build_k8s_network_policy


@runtime_checkable
class OperatorClusterClient(Protocol):
    """Abstract Kubernetes cluster operations used by operator handlers."""

    async def apply(self, manifest: dict[str, Any]) -> dict[str, Any]:
        """Apply a Kubernetes manifest."""
        ...

    async def delete(self, kind: str, name: str, namespace: str) -> None:
        """Delete a Kubernetes resource."""
        ...

    async def list_pods(self, namespace: str) -> list[dict[str, Any]]:
        """List pods in namespace."""
        ...


@dataclass(slots=True)
class InMemoryClusterClient:
    """Offline cluster state store for operator tests and dry runs."""

    objects: dict[tuple[str, str, str], dict[str, Any]] = field(default_factory=dict)

    async def apply(self, manifest: dict[str, Any]) -> dict[str, Any]:
        kind = str(manifest.get("kind", "Resource"))
        meta = manifest.get("metadata", {})
        ns = str(meta.get("namespace", "default"))
        name = str(meta.get("name", ""))
        self.objects[(kind, ns, name)] = manifest
        return manifest

    async def delete(self, kind: str, name: str, namespace: str) -> None:
        self.objects.pop((kind, namespace, name), None)

    async def list_pods(self, namespace: str) -> list[dict[str, Any]]:
        return [
            obj
            for (kind, ns, _), obj in self.objects.items()
            if kind == "Pod" and ns == namespace
        ]


HandlerFn = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]


class HandlerRegistry:
    """Registry mapping CRD event types (create/update/delete/timer) to handlers."""

    def __init__(self) -> None:
        self._handlers: dict[str, HandlerFn] = {}

    def register(self, event_name: str, fn: HandlerFn) -> None:
        """Register an async handler for event_name."""
        self._handlers[event_name] = fn

    def get(self, event_name: str) -> HandlerFn | None:
        """Look up handler for event_name."""
        return self._handlers.get(event_name)

    async def dispatch(
        self, event_name: str, resource: dict[str, Any]
    ) -> dict[str, Any]:
        """Invoke the registered handler for event_name."""
        fn = self._handlers.get(event_name)
        if fn is None:
            raise KeyError(f"No operator handler registered for {event_name!r}")
        return await fn(resource)


class ClaimReconciler:
    """Reconciles SandboxClaim objects into hardened gVisor Pods + NetworkPolicy."""

    def __init__(
        self,
        cluster: OperatorClusterClient | None = None,
        metrics: OperatorMetrics | None = None,
    ) -> None:
        self.cluster: OperatorClusterClient = cluster or InMemoryClusterClient()
        self.metrics = metrics or OperatorMetrics()

    async def reconcile_claim(self, claim: dict[str, Any]) -> dict[str, Any]:
        """Ensure Pod and NetworkPolicy exist for claim and return status patch."""
        meta = claim.get("metadata", {})
        spec = claim.get("spec", {})
        namespace = str(meta.get("namespace", "manus-sandboxes"))
        claim_name = str(meta.get("name", "claim"))
        labels = meta.get("labels", {})
        sandbox_id = str(labels.get("manus.ai/sandbox-id") or claim_name)
        task_id = str(spec.get("taskId", "unknown"))
        image = str(spec.get("image", "manus/sandbox-minimal:latest"))
        runtime_class = str(spec.get("runtimeClassName", "gvisor"))
        ttl_seconds = int(spec.get("ttlSeconds", 3600))
        res_cfg = spec.get("resources", {})

        sbx_spec = SandboxSpec(
            image=image,
            limits=ResourceLimits(
                cpu_cores=float(res_cfg.get("cpuCores", 1.0)),
                memory_mb=int(res_cfg.get("memoryMb", 1024)),
                disk_mb=int(res_cfg.get("diskMb", 4096)),
            ),
        )
        from packages.sandbox.providers.k8s import build_sandbox_pod_manifest

        pod = build_sandbox_pod_manifest(
            sandbox_id,
            task_id,
            sbx_spec,
            namespace=namespace,
            runtime_class=runtime_class,
        )
        netpol = build_k8s_network_policy(sandbox_id, namespace)
        await self.cluster.apply(netpol)
        await self.cluster.apply(pod)

        pod_name = str(pod["metadata"]["name"])
        expires_at = (datetime.now(UTC) + timedelta(seconds=ttl_seconds)).isoformat()
        self.metrics.inc_reconciled()
        return {
            "phase": "Ready",
            "podName": pod_name,
            "endpoint": f"http://{pod_name}.{namespace}.svc.cluster.local:8081",
            "expiresAt": expires_at,
        }

    async def delete_claim(self, claim: dict[str, Any]) -> dict[str, Any]:
        """Clean up Pod and NetworkPolicy associated with a deleted SandboxClaim."""
        meta = claim.get("metadata", {})
        namespace = str(meta.get("namespace", "manus-sandboxes"))
        claim_name = str(meta.get("name", "claim"))
        labels = meta.get("labels", {})
        sandbox_id = str(labels.get("manus.ai/sandbox-id") or claim_name)
        short = sandbox_id[:12].lower()
        await self.cluster.delete("Pod", f"sbx-{short}", namespace)
        await self.cluster.delete("NetworkPolicy", f"sbx-egress-{short}", namespace)
        self.metrics.inc_deleted()
        return {"phase": "Deleted"}


__all__ = [
    "ClaimReconciler",
    "HandlerFn",
    "HandlerRegistry",
    "InMemoryClusterClient",
    "OperatorClusterClient",
]
