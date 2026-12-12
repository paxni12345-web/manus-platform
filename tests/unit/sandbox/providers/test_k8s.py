"""Unit tests for KubernetesProvider and manifest builders."""

from __future__ import annotations

from typing import Literal

import pytest

from packages.config.settings import (
    DatabaseSettings,
    RedisSettings,
    SandboxSettings,
    Settings,
)
from packages.contracts.sandbox import (
    ExecRequest,
    NetworkPolicy,
    ResourceLimits,
    SandboxSpec,
    SandboxStatus,
)
from packages.sandbox.operator import handlers as _operator_handlers  # noqa: F401
from packages.sandbox.providers.base import SandboxProviderError
from packages.sandbox.providers.k8s import (
    DEFAULT_NAMESPACE,
    DEFAULT_RUNTIME_CLASS,
    KubernetesProvider,
    build_pod_network_policy,
    build_sandbox_claim_manifest,
    build_sandbox_pod_manifest,
)


def _spec(
    *, mode: Literal["restricted_public", "none"] = "restricted_public"
) -> SandboxSpec:
    return SandboxSpec(
        image="manus/sandbox:latest",
        limits=ResourceLimits(cpu_cores=1.5, memory_mb=2048, disk_mb=4096),
        network=NetworkPolicy(mode=mode, allow_domains=["pypi.org"]),
        env={"FOO": "bar"},
    )


def test_build_sandbox_pod_manifest_hardened() -> None:
    manifest = build_sandbox_pod_manifest("sbx1234567890ab", "task1", _spec())
    assert manifest["kind"] == "Pod"
    assert manifest["metadata"]["namespace"] == DEFAULT_NAMESPACE
    spec = manifest["spec"]
    assert spec["runtimeClassName"] == DEFAULT_RUNTIME_CLASS
    assert spec["automountServiceAccountToken"] is False
    assert spec["securityContext"]["runAsNonRoot"] is True
    ctr = spec["containers"][0]
    assert ctr["securityContext"]["readOnlyRootFilesystem"] is True
    assert ctr["securityContext"]["allowPrivilegeEscalation"] is False
    assert ctr["securityContext"]["capabilities"] == {"drop": ["ALL"]}
    assert ctr["resources"]["limits"]["cpu"] == "1500m"
    assert ctr["resources"]["limits"]["memory"] == "2048Mi"
    env_names = {item["name"] for item in ctr["env"]}
    assert {"FOO", "MPLBACKEND"} <= env_names


def test_build_sandbox_claim_and_network_policy() -> None:
    claim = build_sandbox_claim_manifest("sbx1234567890ab", "task1", _spec())
    assert claim["kind"] == "SandboxClaim"
    assert claim["spec"]["taskId"] == "task1"
    assert claim["spec"]["resources"]["memoryMb"] == 2048

    netpol_none = build_pod_network_policy("sbx1234567890ab", _spec(mode="none"))
    assert netpol_none["kind"] == "NetworkPolicy"
    assert netpol_none["spec"]["egress"] == []

    netpol_allow = build_pod_network_policy(
        "sbx1234567890ab", _spec(mode="restricted_public")
    )
    assert len(netpol_allow["spec"]["egress"]) > 0


async def test_k8s_provider_lifecycle_offline() -> None:
    provider = KubernetesProvider(
        settings=Settings.model_construct(
            sandbox=SandboxSettings(),
            db=DatabaseSettings.model_construct(),
            redis=RedisSettings.model_construct(),
        )
    )
    info = await provider.create("task-1", _spec())
    assert info.provider == "k8s"
    assert info.status == SandboxStatus.ready
    assert await provider.get_endpoint(info.id) == info.endpoint

    res = await provider.exec_raw(info.id, ExecRequest(command="echo hi"))
    assert res.exit_code == 0

    stopped = await provider.stop(info.id)
    assert stopped.status == SandboxStatus.stopped
    assert stopped.endpoint is None

    with pytest.raises(SandboxProviderError):
        await provider.exec_raw(info.id, ExecRequest(command="echo"))

    started = await provider.start(info.id)
    assert started.status == SandboxStatus.ready
    assert len(await provider.list()) == 1

    await provider.delete(info.id)
    assert await provider.list() == []
    with pytest.raises(SandboxProviderError):
        await provider.get_endpoint(info.id)


def test_k8s_and_gvisor_registry_and_production_guard() -> None:
    from packages.sandbox.providers import GVisorDockerProvider, create_provider

    cfg = Settings.model_construct(
        app_env="test",
        sandbox=SandboxSettings(),
        db=DatabaseSettings.model_construct(),
        redis=RedisSettings.model_construct(),
    )
    assert isinstance(create_provider("k8s", settings=cfg), KubernetesProvider)
    gvisor = create_provider("gvisor_docker", settings=cfg)
    assert isinstance(gvisor, GVisorDockerProvider)
    prod_cfg = cfg.model_copy(update={"app_env": "production"})
    with pytest.raises(SandboxProviderError, match="production"):
        KubernetesProvider(settings=prod_cfg)
