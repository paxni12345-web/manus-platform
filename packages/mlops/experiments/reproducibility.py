"""Reproducibility manifest capture and re-run verification."""

from __future__ import annotations

import hashlib
import platform
import random
import sys
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ReproManifest:
    seed: int
    commit_sha: str
    python_version: str
    platform_system: str
    env_fingerprint: str


@dataclass(frozen=True, slots=True)
class ReproVerificationResult:
    manifest: ReproManifest
    first_metrics: dict[str, float]
    rerun_metrics: dict[str, float]
    max_abs_diff: float
    reproducible: bool


ReproRunFn = Callable[[random.Random], dict[str, float]]


def capture_repro_manifest(seed: int, commit_sha: str) -> ReproManifest:
    """Capture deterministic environment, commit, and seed metadata."""
    if seed < 0:
        raise ValueError("seed must be non-negative")
    if len(commit_sha) < 7:
        raise ValueError("commit_sha must be at least 7 characters")
    py_ver = sys.version.split()[0]
    sys_name = platform.system()
    raw = f"{seed}|{commit_sha}|{py_ver}|{sys_name}"
    fingerprint = hashlib.sha256(raw.encode()).hexdigest()[:16]
    return ReproManifest(
        seed=seed,
        commit_sha=commit_sha,
        python_version=py_ver,
        platform_system=sys_name,
        env_fingerprint=fingerprint,
    )


def verify_reproducibility(
    manifest: ReproManifest,
    run_fn: ReproRunFn,
    *,
    tolerance: float = 1e-6,
) -> ReproVerificationResult:
    """Execute run_fn twice with identical seed and verify metrics tolerance."""
    first = run_fn(random.Random(manifest.seed))  # noqa: S311
    rerun = run_fn(random.Random(manifest.seed))  # noqa: S311

    all_keys = set(first) | set(rerun)
    max_diff = 0.0
    for key in all_keys:
        diff = abs(first.get(key, 0.0) - rerun.get(key, 0.0))
        if diff > max_diff:
            max_diff = diff

    return ReproVerificationResult(
        manifest=manifest,
        first_metrics=first,
        rerun_metrics=rerun,
        max_abs_diff=max_diff,
        reproducible=max_diff <= tolerance and set(first) == set(rerun),
    )
