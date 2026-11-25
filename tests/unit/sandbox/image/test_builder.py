"""Unit tests for ImageBuilder and matrix.yaml loading."""

from __future__ import annotations

from pathlib import Path

from packages.sandbox.image.builder import (
    ImageBuilder,
    OfflineBuildBackend,
    load_image_matrix,
)


async def test_image_builder_offline_dry_run_builds_selected_targets(
    tmp_path: Path,
) -> None:
    matrix = tmp_path / "matrix.yaml"
    matrix.write_text(
        """
registry: ghcr.io/manus-ai
platforms:
  - linux/amd64
variants:
  minimal:
    dockerfile: Dockerfile.minimal
    repository: sandbox-minimal
    tags: ["latest", "v1"]
    cache_from: ["type=gha"]
  full:
    dockerfile: Dockerfile.full
    repository: sandbox-full
    tags: ["latest"]
""".strip(),
        encoding="utf-8",
    )

    targets = load_image_matrix(matrix)
    assert len(targets) == 2
    assert targets[0].repository == "ghcr.io/manus-ai/sandbox-minimal"

    backend = OfflineBuildBackend()
    builder = ImageBuilder(backend=backend)
    results = await builder.build_matrix(
        matrix_path=matrix, variants={"minimal"}, push=False
    )
    assert len(results) == 1
    res = results[0]
    assert res.variant == "minimal"
    assert res.image_refs == (
        "ghcr.io/manus-ai/sandbox-minimal:latest",
        "ghcr.io/manus-ai/sandbox-minimal:v1",
    )
    assert res.digest.startswith("sha256:")
    assert res.cached is True
    assert res.pushed is False
    assert len(backend.built_targets) == 1
