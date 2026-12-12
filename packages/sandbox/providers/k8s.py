"""Kubernetes SandboxProvider using CRD/Pod manifests with gVisor and NetworkPolicy.

Callers: Sandbox provider registry when SANDBOX_PROVIDER=k8s.
Constraints: Uses injectable K8sClient protocol or offline store; zero live k8s calls.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol, runtime_checkable

from packages.config import Settings, get_settings
from packages.config.limits import SANDBOX_HARD_TTL_SECONDS
from packages.contracts.common import SandboxId, TaskId, new_ulid
from packages.contracts.sandbox import (
    ExecRequest,
    ExecResult,
    SandboxInfo,
    SandboxSpec,
    SandboxStatus,
)
from packages.sandbox.network_policy import validate_network_policy
from packages.sandbox.operator.network_policy import build_k8s_network_policy
from packages.sandbox.providers.base import SandboxProviderError

DEFAULT_RUNTIME_CLASS = "gvisor"
DEFAULT_NAMESPACE = "manus-sandboxes"


@runtime_checkable
class K8sClient(Protocol):
    """Protocol for Kubernetes control-plane operations (Pod/CRD/NetworkPolicy)."""

    async def apply_manifest(self, manifest: dict[str, Any]) -> dict[str, Any]: ...
    async def delete_resource(self, kind: str, name: str, namespace: str) -> None: ...
    async def exec_pod(
        self, name: str, namespace: str, request: ExecRequest
    ) -> ExecResult: ...


@dataclass(slots=True)
class _InMemoryK8sClient:
    resources: dict[tuple[str, str, str], dict[str, Any]] = field(default_factory=dict)

    async def apply_manifest(self, manifest: dict[str, Any]) -> dict[str, Any]:
        meta = manifest.get("metadata", {})
        key = (
            str(manifest.get("kind", "")),
            str(meta.get("namespace", DEFAULT_NAMESPACE)),
            str(meta.get("name", "")),
        )
        self.resources[key] = manifest
        return manifest

    async def delete_resource(self, kind: str, name: str, namespace: str) -> None:
        self.resources.pop((kind, namespace, name), None)

    async def exec_pod(
        self, name: str, namespace: str, request: ExecRequest
    ) -> ExecResult:
        if ("Pod", namespace, name) not in self.resources:
            raise SandboxProviderError(f"Pod {namespace}/{name} not found")
        return ExecResult(exit_code=0, stdout="", stderr="", duration_ms=1)


def _manifest(
    api_version: str,
    kind: str,
    name: str,
    namespace: str,
    spec: dict[str, Any],
    labels: dict[str, str] | None = None,
) -> dict[str, Any]:
    meta: dict[str, Any] = {"name": name, "namespace": namespace}
    if labels:
        meta["labels"] = labels
    return {"apiVersion": api_version, "kind": kind, "metadata": meta, "spec": spec}


def build_sandbox_pod_manifest(
    sandbox_id: str,
    task_id: str,
    spec: SandboxSpec,
    *,
    namespace: str = DEFAULT_NAMESPACE,
    runtime_class: str = DEFAULT_RUNTIME_CLASS,
) -> dict[str, Any]:
    """Build a hardened gVisor Pod manifest for a sandbox."""
    cpu = f"{max(100, int(spec.limits.cpu_cores * 1000))}m"
    mem = f"{max(128, spec.limits.memory_mb)}Mi"
    env = [
        {"name": k, "value": v} for k, v in {**spec.env, "MPLBACKEND": "Agg"}.items()
    ]
    ctr_sec = dict(
        allowPrivilegeEscalation=False,
        readOnlyRootFilesystem=True,
        capabilities={"drop": ["ALL"]},
    )
    pod_sec = dict(
        runAsNonRoot=True,
        runAsUser=10001,
        runAsGroup=10001,
        fsGroup=10001,
        seccompProfile={"type": "RuntimeDefault"},
    )
    lim = {"cpu": cpu, "memory": mem, "ephemeral-storage": f"{spec.limits.disk_mb}Mi"}
    ctr = dict(
        name="sandbox",
        image=spec.image,
        env=env,
        ports=[{"containerPort": 8081, "name": "toolserver"}],
        securityContext=ctr_sec,
        resources={"requests": {"cpu": cpu, "memory": mem}, "limits": lim},
    )
    labels = {"manus.ai/sandbox-id": sandbox_id, "manus.ai/task-id": task_id}
    pod_spec = dict(
        runtimeClassName=runtime_class,
        automountServiceAccountToken=False,
        restartPolicy="Never",
        securityContext=pod_sec,
        containers=[ctr],
    )
    return _manifest(
        "v1", "Pod", f"sbx-{sandbox_id[:12].lower()}", namespace, pod_spec, labels
    )


def build_sandbox_claim_manifest(
    sandbox_id: str,
    task_id: str,
    spec: SandboxSpec,
    *,
    namespace: str = DEFAULT_NAMESPACE,
    runtime_class: str = DEFAULT_RUNTIME_CLASS,
) -> dict[str, Any]:
    """Build a SandboxClaim CRD manifest for operator reconciliation."""
    res = dict(
        cpuCores=spec.limits.cpu_cores,
        memoryMb=spec.limits.memory_mb,
        diskMb=spec.limits.disk_mb,
    )
    claim_spec = dict(
        taskId=task_id,
        image=spec.image,
        runtimeClassName=runtime_class,
        ttlSeconds=SANDBOX_HARD_TTL_SECONDS,
        resources=res,
    )
    return _manifest(
        "sandbox.manus.ai/v1alpha1",
        "SandboxClaim",
        f"claim-{sandbox_id[:12].lower()}",
        namespace,
        claim_spec,
        {"manus.ai/sandbox-id": sandbox_id},
    )


def build_pod_network_policy(
    sandbox_id: str, spec: SandboxSpec, *, namespace: str = DEFAULT_NAMESPACE
) -> dict[str, Any]:
    """Build a per-sandbox NetworkPolicy blocking RFC1918 and metadata CIDRs."""
    validated = validate_network_policy(spec.network)
    policy = build_k8s_network_policy(sandbox_id, namespace)
    if validated.mode == "none":
        policy["spec"]["egress"] = []
    return policy


class KubernetesProvider:
    """Kubernetes SandboxProvider creating Pod, SandboxClaim, and NetworkPolicy."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        client: K8sClient | None = None,
        namespace: str = DEFAULT_NAMESPACE,
        runtime_class: str = DEFAULT_RUNTIME_CLASS,
    ) -> None:
        self._settings = settings or get_settings()
        if client is not None:
            self._client: K8sClient = client
        elif self._settings.app_env == "production":
            raise SandboxProviderError(
                "KubernetesProvider requires an explicit K8sClient in production"
            )
        else:
            self._client = _InMemoryK8sClient()
        self._namespace = namespace
        self._runtime_class = runtime_class
        self._sandboxes: dict[str, SandboxInfo] = {}

    def _require(self, sandbox_id: str) -> SandboxInfo:
        info = self._sandboxes.get(sandbox_id)
        if info is None:
            raise SandboxProviderError(f"K8s sandbox not found: {sandbox_id}")
        return info

    def _endpoint(self, sandbox_id: str) -> str:
        pod_name = f"sbx-{sandbox_id[:12].lower()}"
        return f"http://{pod_name}.{self._namespace}.svc.cluster.local:8081"

    def _set_status(
        self, sandbox_id: str, status: SandboxStatus, endpoint: str | None
    ) -> SandboxInfo:
        info = self._require(sandbox_id)
        updated = info.model_copy(update={"status": status, "endpoint": endpoint})
        self._sandboxes[sandbox_id] = updated
        return updated

    async def create(self, task_id: str, spec: SandboxSpec) -> SandboxInfo:
        """Provision a SandboxClaim, hardened gVisor Pod, and NetworkPolicy."""
        _ = self._settings.sandbox
        sid = new_ulid()
        ns, rc = self._namespace, self._runtime_class
        manifests = (
            build_sandbox_claim_manifest(
                sid, task_id, spec, namespace=ns, runtime_class=rc
            ),
            build_pod_network_policy(sid, spec, namespace=ns),
            build_sandbox_pod_manifest(
                sid, task_id, spec, namespace=ns, runtime_class=rc
            ),
        )
        for m in manifests:
            await self._client.apply_manifest(m)
        now = datetime.now(UTC)
        info = SandboxInfo(
            id=SandboxId(sid),
            task_id=TaskId(task_id),
            provider="k8s",
            external_id=f"{ns}/sbx-{sid[:12].lower()}",
            status=SandboxStatus.ready,
            endpoint=self._endpoint(sid),
            created_at=now,
            expires_at=now + timedelta(seconds=SANDBOX_HARD_TTL_SECONDS),
        )
        self._sandboxes[sid] = info
        return info

    async def start(self, sandbox_id: str) -> SandboxInfo:
        ep = self._endpoint(sandbox_id)
        return self._set_status(sandbox_id, SandboxStatus.ready, ep)

    async def stop(self, sandbox_id: str) -> SandboxInfo:
        return self._set_status(sandbox_id, SandboxStatus.stopped, None)

    async def delete(self, sandbox_id: str) -> None:
        self._require(sandbox_id)
        s = sandbox_id[:12].lower()
        for kind, pfx in (
            ("Pod", "sbx"),
            ("NetworkPolicy", "netpol"),
            ("SandboxClaim", "claim"),
        ):
            await self._client.delete_resource(kind, f"{pfx}-{s}", self._namespace)
        self._sandboxes.pop(sandbox_id, None)

    async def exec_raw(self, sandbox_id: str, request: ExecRequest) -> ExecResult:
        info = self._require(sandbox_id)
        if info.status != SandboxStatus.ready:
            raise SandboxProviderError(
                f"K8s sandbox {sandbox_id} is {info.status.value}"
            )
        pod = f"sbx-{sandbox_id[:12].lower()}"
        return await self._client.exec_pod(pod, self._namespace, request)

    async def get_endpoint(self, sandbox_id: str) -> str | None:
        return self._require(sandbox_id).endpoint

    async def list(self) -> list[SandboxInfo]:
        return list(self._sandboxes.values())


__all__ = [
    "DEFAULT_NAMESPACE",
    "DEFAULT_RUNTIME_CLASS",
    "K8sClient",
    "KubernetesProvider",
    "build_pod_network_policy",
    "build_sandbox_claim_manifest",
    "build_sandbox_pod_manifest",
]
