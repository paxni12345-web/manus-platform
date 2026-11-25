"""Matrix-driven sandbox image builder, tagger, and pusher with cache support.

Callers: CI image pipeline and image build unit tests.
Constraints: Uses injectable BuildBackend protocol; offline default backend.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import yaml

DEFAULT_MATRIX_PATH = Path(__file__).with_name("matrix.yaml")


@dataclass(frozen=True, slots=True)
class ImageBuildTarget:
    """Single variant build specification parsed from matrix.yaml."""

    variant: str
    dockerfile: str
    repository: str
    tags: tuple[str, ...]
    platforms: tuple[str, ...]
    cache_from: tuple[str, ...] = ()
    build_args: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class BuildResult:
    """Outcome of building (and optionally pushing) an image target."""

    variant: str
    image_refs: tuple[str, ...]
    digest: str
    cached: bool
    pushed: bool


@runtime_checkable
class BuildBackend(Protocol):
    """Protocol for container build/tag/push execution (e.g. buildx or mock)."""

    async def build(
        self, target: ImageBuildTarget, *, push: bool = False
    ) -> BuildResult:
        """Build, tag, and optionally push an ImageBuildTarget."""
        ...


@dataclass(slots=True)
class OfflineBuildBackend:
    """Deterministic offline build backend for CI dry-runs and unit tests."""

    built_targets: list[ImageBuildTarget] = field(default_factory=list)

    async def build(
        self, target: ImageBuildTarget, *, push: bool = False
    ) -> BuildResult:
        self.built_targets.append(target)
        digest_input = f"{target.variant}:{target.dockerfile}:{','.join(target.tags)}"
        digest = "sha256:" + hashlib.sha256(digest_input.encode("utf-8")).hexdigest()
        refs = tuple(f"{target.repository}:{t}" for t in target.tags)
        return BuildResult(
            variant=target.variant,
            image_refs=refs,
            digest=digest,
            cached=bool(target.cache_from),
            pushed=push,
        )


def load_image_matrix(path: Path = DEFAULT_MATRIX_PATH) -> list[ImageBuildTarget]:
    """Parse matrix.yaml into a list of ImageBuildTarget definitions."""
    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    registry = str(raw.get("registry", "ghcr.io/manus-ai")).rstrip("/")
    platforms = tuple(str(p) for p in raw.get("platforms", ["linux/amd64"]))
    variants: dict[str, Any] = raw.get("variants", {})

    targets: list[ImageBuildTarget] = []
    for name, cfg in variants.items():
        repo = str(cfg.get("repository", f"sandbox-{name}"))
        full_repo = f"{registry}/{repo}" if "/" not in repo else repo
        tags = tuple(str(t) for t in cfg.get("tags", ["latest"]))
        cache_from = tuple(str(c) for c in cfg.get("cache_from", []))
        targets.append(
            ImageBuildTarget(
                variant=str(name),
                dockerfile=str(cfg["dockerfile"]),
                repository=full_repo,
                tags=tags,
                platforms=platforms,
                cache_from=cache_from,
            )
        )
    return targets


class ImageBuilder:
    """Orchestrates building and pushing sandbox image variants from matrix.yaml."""

    def __init__(self, backend: BuildBackend | None = None) -> None:
        self._backend: BuildBackend = backend or OfflineBuildBackend()

    async def build_matrix(
        self,
        *,
        matrix_path: Path = DEFAULT_MATRIX_PATH,
        variants: set[str] | None = None,
        push: bool = False,
    ) -> list[BuildResult]:
        """Build all (or selected) variants defined in matrix_path."""
        targets = load_image_matrix(matrix_path)
        if variants is not None:
            targets = [t for t in targets if t.variant in variants]
        results: list[BuildResult] = []
        for target in targets:
            results.append(await self._backend.build(target, push=push))
        return results


__all__ = [
    "BuildBackend",
    "BuildResult",
    "DEFAULT_MATRIX_PATH",
    "ImageBuildTarget",
    "ImageBuilder",
    "OfflineBuildBackend",
    "load_image_matrix",
]
