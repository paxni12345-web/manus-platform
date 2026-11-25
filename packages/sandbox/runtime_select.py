"""Select sandbox provider and image variant from workload type and org plan.

Callers: Sandbox manager, orchestrator runtime selector, and warm pool.
Constraints: Pure selection logic; zero DB or agent_core imports.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from packages.contracts.sandbox import NetworkPolicy, ResourceLimits, SandboxSpec


class WorkloadType(StrEnum):
    """Task workload categories mapped to specialized sandbox image variants."""

    MINIMAL = "minimal"
    BROWSER = "browser-only"
    DATA_SCIENCE = "data-science"
    NODE_WEB = "node-web"
    FULL = "full"


class PlanTier(StrEnum):
    """Subscription tiers governing provider isolation and compute ceiling."""

    FREE = "free"
    PRO = "pro"
    TEAM = "team"
    ENTERPRISE = "enterprise"


class ImageVariant(StrEnum):
    """Available hardened sandbox container image variants."""

    MINIMAL = "minimal"
    BROWSER = "browser"
    DATA_SCIENCE = "data-science"
    NODE_WEB = "node-web"
    FULL = "full"


IMAGE_TAGS: Final[dict[ImageVariant, str]] = {
    ImageVariant.MINIMAL: "manus/sandbox-minimal:latest",
    ImageVariant.BROWSER: "manus/sandbox-browser:latest",
    ImageVariant.DATA_SCIENCE: "manus/sandbox-data-science:latest",
    ImageVariant.NODE_WEB: "manus/sandbox-node-web:latest",
    ImageVariant.FULL: "manus/sandbox:latest",
}

_WORKLOAD_TO_VARIANT: Final[dict[WorkloadType, ImageVariant]] = {
    WorkloadType.MINIMAL: ImageVariant.MINIMAL,
    WorkloadType.BROWSER: ImageVariant.BROWSER,
    WorkloadType.DATA_SCIENCE: ImageVariant.DATA_SCIENCE,
    WorkloadType.NODE_WEB: ImageVariant.NODE_WEB,
    WorkloadType.FULL: ImageVariant.FULL,
}

_PLAN_PROVIDER_MAP: Final[dict[PlanTier, str]] = {
    PlanTier.FREE: "gvisor_docker",
    PlanTier.PRO: "k8s",
    PlanTier.TEAM: "k8s",
    PlanTier.ENTERPRISE: "firecracker",
}

_PLAN_LIMITS: Final[dict[PlanTier, ResourceLimits]] = {
    PlanTier.FREE: ResourceLimits(cpu_cores=1.0, memory_mb=1024, disk_mb=2048),
    PlanTier.PRO: ResourceLimits(cpu_cores=2.0, memory_mb=2048, disk_mb=8192),
    PlanTier.TEAM: ResourceLimits(cpu_cores=4.0, memory_mb=4096, disk_mb=16384),
    PlanTier.ENTERPRISE: ResourceLimits(cpu_cores=8.0, memory_mb=8192, disk_mb=32768),
}


@dataclass(frozen=True, slots=True)
class RuntimeSelection:
    """Resolved provider, image variant, and SandboxSpec for a task."""

    provider: str
    variant: ImageVariant
    image: str
    limits: ResourceLimits
    reason: str

    def to_sandbox_spec(
        self,
        *,
        network: NetworkPolicy | None = None,
        env: dict[str, str] | None = None,
    ) -> SandboxSpec:
        """Build a SandboxSpec from this runtime selection."""
        return SandboxSpec(
            image=self.image,
            limits=self.limits,
            network=network or NetworkPolicy(),
            env=dict(env or {}),
        )


def infer_workload_type(hints: list[str] | tuple[str, ...] | set[str]) -> WorkloadType:
    """Infer WorkloadType from tool names or capability hints."""
    normalized = {h.strip().lower() for h in hints if h.strip()}
    if normalized & {"pandas", "duckdb", "matplotlib", "jupyter", "numpy", "scipy"}:
        return WorkloadType.DATA_SCIENCE
    if normalized & {"vite", "pnpm", "npm", "node", "next", "react"}:
        return WorkloadType.NODE_WEB
    if normalized & {"browser", "playwright", "chromium", "web_browse"}:
        return WorkloadType.BROWSER
    if normalized & {"libreoffice", "ffmpeg", "pandoc", "full"}:
        return WorkloadType.FULL
    return WorkloadType.MINIMAL


def select_runtime(
    workload: WorkloadType | str = WorkloadType.MINIMAL,
    plan: PlanTier | str = PlanTier.PRO,
    *,
    preferred_provider: str | None = None,
    image_registry: str | None = None,
    needs_gpu: bool = False,
) -> RuntimeSelection:
    """Select optimal sandbox provider, image variant, and resource limits."""
    wl = WorkloadType(workload) if isinstance(workload, str) else workload
    tier = PlanTier(plan) if isinstance(plan, str) else plan
    variant = _WORKLOAD_TO_VARIANT[wl]
    base_tag = IMAGE_TAGS[variant]
    image = f"{image_registry.rstrip('/')}/{base_tag}" if image_registry else base_tag

    provider = preferred_provider.strip().lower() if preferred_provider else ""
    if not provider:
        provider = "k8s" if needs_gpu else _PLAN_PROVIDER_MAP[tier]

    base_limits = _PLAN_LIMITS[tier]
    if wl == WorkloadType.DATA_SCIENCE and base_limits.memory_mb < 4096:
        limits = base_limits.model_copy(update={"memory_mb": 4096})
    elif wl == WorkloadType.BROWSER and base_limits.memory_mb < 2048:
        limits = base_limits.model_copy(update={"memory_mb": 2048})
    else:
        limits = base_limits

    reason = f"workload={wl.value},plan={tier.value},provider={provider}"
    return RuntimeSelection(
        provider=provider,
        variant=variant,
        image=image,
        limits=limits,
        reason=reason,
    )


__all__ = [
    "IMAGE_TAGS",
    "ImageVariant",
    "PlanTier",
    "RuntimeSelection",
    "WorkloadType",
    "infer_workload_type",
    "select_runtime",
]
