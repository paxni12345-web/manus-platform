"""Local model manager (Ollama/vLLM) with pre-load RAM/VRAM/disk resource checks.

Callers: Local inference setup, router, and unit tests.
Constraints: Refuses to load or pull models when host resources are insufficient.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from packages.llm.local.health import LocalBackend


@dataclass(frozen=True, slots=True)
class ResourceSnapshot:
    """Available host memory and storage resources in megabytes."""

    free_ram_mb: int
    free_vram_mb: int
    free_disk_mb: int


@dataclass(frozen=True, slots=True)
class LocalModelSpec:
    """Resource requirements for a local Ollama or vLLM model."""

    model_id: str
    backend: LocalBackend = LocalBackend.ollama
    required_ram_mb: int = 4096
    required_vram_mb: int = 0
    required_disk_mb: int = 4096


@dataclass(frozen=True, slots=True)
class ModelLoadResult:
    """Outcome of attempting to load or unload a local model."""

    model_id: str
    loaded: bool
    reason: str


class LocalModelManager:
    """Tracks loaded local models and enforces resource sufficiency before loading."""

    def __init__(
        self,
        *,
        resource_probe: Callable[[], ResourceSnapshot] | None = None,
    ) -> None:
        self._probe = resource_probe or (
            lambda: ResourceSnapshot(
                free_ram_mb=16_384, free_vram_mb=8_192, free_disk_mb=50_000
            )
        )
        self._loaded: dict[str, LocalModelSpec] = {}

    def check_resources(self, spec: LocalModelSpec) -> tuple[bool, str]:
        """Verify host has enough RAM, VRAM, and disk for spec."""
        snap = self._probe()
        if snap.free_ram_mb < spec.required_ram_mb:
            return False, f"insufficient_ram:{snap.free_ram_mb}<{spec.required_ram_mb}"
        if snap.free_vram_mb < spec.required_vram_mb:
            return (
                False,
                f"insufficient_vram:{snap.free_vram_mb}<{spec.required_vram_mb}",
            )
        if snap.free_disk_mb < spec.required_disk_mb:
            return (
                False,
                f"insufficient_disk:{snap.free_disk_mb}<{spec.required_disk_mb}",
            )
        return True, "ok"

    def load(self, spec: LocalModelSpec) -> ModelLoadResult:
        """Load model if already loaded or host resources are sufficient."""
        if spec.model_id in self._loaded:
            return ModelLoadResult(spec.model_id, True, "already_loaded")
        ok, reason = self.check_resources(spec)
        if not ok:
            return ModelLoadResult(spec.model_id, False, reason)
        self._loaded[spec.model_id] = spec
        return ModelLoadResult(spec.model_id, True, "loaded")

    def unload(self, model_id: str) -> bool:
        """Unload model from active registry; return True if it was loaded."""
        return self._loaded.pop(model_id, None) is not None

    def list_loaded(self) -> tuple[str, ...]:
        """Return tuple of currently loaded local model identifiers."""
        return tuple(self._loaded.keys())


__all__ = [
    "LocalModelManager",
    "LocalModelSpec",
    "ModelLoadResult",
    "ResourceSnapshot",
]
