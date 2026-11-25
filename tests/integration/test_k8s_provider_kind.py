"""Offline integration tests for KubernetesProvider lifecycle and NetworkPolicy."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest

from packages.config.settings import get_settings
from packages.contracts.sandbox import (
    ExecRequest,
    ExecResult,
    NetworkPolicy,
    ResourceLimits,
    SandboxSpec,
    SandboxStatus,
)
from packages.sandbox.operator import network_policy as _netpol  # noqa: F401
from packages.sandbox.providers.base import SandboxProviderError
from packages.sandbox.providers.k8s import KubernetesProvider


@dataclass
class RecordingK8sClient:
    """Fake K8sClient simulating kind cluster manifest storage and exec."""

    applied: list[dict[str, Any]] = field(default_factory=list)
    deleted: list[tuple[str, str, str]] = field(default_factory=list)
    resources: dict[tuple[str, str, str], dict[str, Any]] = field(default_factory=dict)

    async def apply_manifest(self, manifest: dict[str, Any]) -> dict[str, Any]:
        meta = manifest["metadata"]
        key = (str(manifest["kind"]), str(meta["namespace"]), str(meta["name"]))
        self.applied.append(manifest)
        self.resources[key] = manifest
        return manifest

    async def delete_resource(self, kind: str, name: str, namespace: str) -> None:
        self.deleted.append((kind, namespace, name))
        self.resources.pop((kind, namespace, name), None)

    async def exec_pod(
        self, name: str, namespace: str, request: ExecRequest
    ) -> ExecResult:
        if ("Pod", namespace, name) not in self.resources:
            raise SandboxProviderError(f"Missing pod {namespace}/{name}")
        return ExecResult(
            exit_code=0, stdout=f"ran:{request.command}", stderr="", duration_ms=2
        )


@pytest.mark.integration
async def test_k8s_provider_creates_hardened_pod_limits_netpol_and_deletes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """KubernetesProvider creates SandboxClaim, NetworkPolicy, Pod, and cleans up."""
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test"
    )
    get_settings.cache_clear()
    fake_k8s = RecordingK8sClient()
    provider = KubernetesProvider(client=fake_k8s, namespace="manus-sandboxes")
    spec = SandboxSpec(
        image="manus-sandbox:test",
        limits=ResourceLimits(cpu_cores=2.0, memory_mb=2048, disk_mb=4096),
        network=NetworkPolicy(
            mode="restricted_public", allow_domains=["api.github.com"]
        ),
    )

    info = await provider.create("task_k8s_1", spec)
    assert info.status == SandboxStatus.ready
    assert info.provider == "k8s"
    assert len(fake_k8s.applied) == 3

    kinds = {m["kind"]: m for m in fake_k8s.applied}
    pod = kinds["Pod"]
    netpol = kinds["NetworkPolicy"]
    claim = kinds["SandboxClaim"]

    assert pod["spec"]["runtimeClassName"] == "gvisor"
    assert pod["spec"]["automountServiceAccountToken"] is False
    assert pod["spec"]["securityContext"]["runAsNonRoot"] is True
    ctr = pod["spec"]["containers"][0]
    assert ctr["securityContext"]["readOnlyRootFilesystem"] is True
    assert ctr["securityContext"]["capabilities"]["drop"] == ["ALL"]
    assert ctr["resources"]["limits"]["cpu"] == "2000m"
    assert ctr["resources"]["limits"]["memory"] == "2048Mi"

    assert claim["spec"]["taskId"] == "task_k8s_1"
    egress_rules = netpol["spec"]["egress"]
    assert len(egress_rules) >= 1

    res = await provider.exec_raw(info.id, ExecRequest(command="echo ok"))
    assert res.exit_code == 0
    assert res.stdout == "ran:echo ok"

    stopped = await provider.stop(info.id)
    assert stopped.status == SandboxStatus.stopped
    with pytest.raises(SandboxProviderError):
        await provider.exec_raw(info.id, ExecRequest(command="echo fail"))

    await provider.delete(info.id)
    assert len(fake_k8s.deleted) == 3
    assert {kind for kind, _, _ in fake_k8s.deleted} == {
        "Pod",
        "NetworkPolicy",
        "SandboxClaim",
    }
    assert await provider.list() == []
    short = info.id[:12].lower()
    assert ("Pod", "manus-sandboxes", f"sbx-{short}") not in fake_k8s.resources
    assert (
        "SandboxClaim",
        "manus-sandboxes",
        f"claim-{short}",
    ) not in fake_k8s.resources


@pytest.mark.integration
async def test_k8s_provider_network_none_strips_egress_rules(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """NetworkPolicy mode='none' produces an empty egress list on the manifest."""
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test"
    )
    get_settings.cache_clear()
    fake_k8s = RecordingK8sClient()
    provider = KubernetesProvider(client=fake_k8s)
    spec = SandboxSpec(image="manus-sandbox:test", network=NetworkPolicy(mode="none"))

    info = await provider.create("task_isolated", spec)
    netpol = next(m for m in fake_k8s.applied if m["kind"] == "NetworkPolicy")
    assert netpol["spec"]["egress"] == []
    await provider.delete(info.id)
