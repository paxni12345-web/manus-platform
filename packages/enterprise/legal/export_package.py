"""Tamper-evident legal evidence export package with SHA-256 manifest & custody log."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256


@dataclass(frozen=True, slots=True)
class ExportedFile:
    """Single evidence file payload included in an export package."""

    relative_path: str
    content: bytes


@dataclass(frozen=True, slots=True)
class CustodyEvent:
    """Chain-of-custody entry recording who handled the evidence package."""

    actor_id: str
    action: str
    timestamp: datetime
    note: str = ""


@dataclass(frozen=True, slots=True)
class ExportPackage:
    """Self-verifying e-discovery export bundle with SHA-256 manifest."""

    package_id: str
    org_id: str
    created_at: datetime
    files: tuple[ExportedFile, ...]
    manifest: dict[str, str]
    manifest_sha256: str
    chain_of_custody: tuple[CustodyEvent, ...]


def _compute_manifest_digest(manifest: dict[str, str]) -> str:
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return sha256(canonical).hexdigest()


def build_export_package(
    *,
    package_id: str,
    org_id: str,
    actor_id: str,
    files: list[ExportedFile],
    created_at: datetime | None = None,
) -> ExportPackage:
    """Create a legal export package with per-file SHA-256 hashes and custody log."""
    ts = created_at or datetime.now(tz=UTC)
    manifest = {f.relative_path: sha256(f.content).hexdigest() for f in files}
    manifest_digest = _compute_manifest_digest(manifest)
    custody = (
        CustodyEvent(
            actor_id=actor_id,
            action="exported",
            timestamp=ts,
            note=f"Exported {len(files)} file(s)",
        ),
    )
    return ExportPackage(
        package_id=package_id,
        org_id=org_id,
        created_at=ts,
        files=tuple(files),
        manifest=manifest,
        manifest_sha256=manifest_digest,
        chain_of_custody=custody,
    )


def verify_export_package(package: ExportPackage) -> bool:
    """Verify every file hash against the manifest and the manifest's own SHA-256."""
    if _compute_manifest_digest(package.manifest) != package.manifest_sha256:
        return False
    if len(package.files) != len(package.manifest):
        return False
    for f in package.files:
        expected = package.manifest.get(f.relative_path)
        if expected is None:
            return False
        if sha256(f.content).hexdigest() != expected:
            return False
    return True


__all__ = [
    "CustodyEvent",
    "ExportPackage",
    "ExportedFile",
    "build_export_package",
    "verify_export_package",
]
