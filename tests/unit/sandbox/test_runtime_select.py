"""Unit tests for sandbox runtime selection and workload inference."""

from __future__ import annotations

from packages.contracts.sandbox import NetworkPolicy
from packages.sandbox.runtime_select import (
    IMAGE_TAGS,
    ImageVariant,
    PlanTier,
    WorkloadType,
    infer_workload_type,
    select_runtime,
)


def test_infer_workload_type_from_hints() -> None:
    assert infer_workload_type(["pandas", "numpy"]) == WorkloadType.DATA_SCIENCE
    assert infer_workload_type(["vite", "pnpm"]) == WorkloadType.NODE_WEB
    assert infer_workload_type(["playwright", "browser"]) == WorkloadType.BROWSER
    assert infer_workload_type(["ffmpeg", "pandoc"]) == WorkloadType.FULL
    assert infer_workload_type(["bash", "curl"]) == WorkloadType.MINIMAL


def test_select_runtime_matrix_by_plan_and_workload() -> None:
    free = select_runtime(WorkloadType.MINIMAL, PlanTier.FREE)
    assert free.provider == "gvisor_docker"
    assert free.image == IMAGE_TAGS[ImageVariant.MINIMAL]
    assert free.limits.memory_mb == 1024

    pro_ds = select_runtime(WorkloadType.DATA_SCIENCE, PlanTier.PRO)
    assert pro_ds.provider == "k8s"
    assert pro_ds.variant == ImageVariant.DATA_SCIENCE
    assert pro_ds.limits.memory_mb == 4096

    free_browser = select_runtime("browser-only", "free")
    assert free_browser.limits.memory_mb == 2048

    ent = select_runtime(
        WorkloadType.FULL,
        PlanTier.ENTERPRISE,
        image_registry="ghcr.io/manus/",
    )
    assert ent.provider == "firecracker"
    assert ent.image == "ghcr.io/manus/manus/sandbox:latest"

    gpu = select_runtime(WorkloadType.MINIMAL, PlanTier.ENTERPRISE, needs_gpu=True)
    assert gpu.provider == "k8s"

    override = select_runtime(
        WorkloadType.NODE_WEB, PlanTier.FREE, preferred_provider="  K8S "
    )
    assert override.provider == "k8s"
    spec = override.to_sandbox_spec(
        network=NetworkPolicy(mode="none"), env={"NODE_ENV": "test"}
    )
    assert spec.image == IMAGE_TAGS[ImageVariant.NODE_WEB]
    assert spec.network.mode == "none"
    assert spec.env == {"NODE_ENV": "test"}
