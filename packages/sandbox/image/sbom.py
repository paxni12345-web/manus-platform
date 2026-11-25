"""SBOM generator adapter (syft-compatible) for hardened sandbox images.

Callers: Image release pipeline and compliance tests.
Constraints: Uses injectable SbomBackend protocol; offline default backend.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class SbomPackage:
    """Single software package entry inside a generated SBOM."""

    name: str
    version: str
    purl: str


@dataclass(frozen=True, slots=True)
class SbomDocument:
    """Generated SBOM document in SPDX or CycloneDX format."""

    image_ref: str
    sbom_format: str
    packages: tuple[SbomPackage, ...]
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_json(self) -> str:
        """Serialize SBOM document to JSON."""
        payload: dict[str, Any] = {
            "image": self.image_ref,
            "format": self.sbom_format,
            "createdAt": self.created_at.isoformat(),
            "packages": [
                {"name": p.name, "version": p.version, "purl": p.purl}
                for p in self.packages
            ],
        }
        return json.dumps(payload, indent=2)


@runtime_checkable
class SbomBackend(Protocol):
    """Protocol for SBOM generation backends (e.g. syft CLI or offline mock)."""

    async def generate(
        self, image_ref: str, *, sbom_format: str = "spdx-json"
    ) -> SbomDocument:
        """Produce an SbomDocument for image_ref."""
        ...


@dataclass(slots=True)
class OfflineSbomBackend:
    """Offline syft-compatible SBOM backend returning deterministic packages."""

    seed_packages: dict[str, list[SbomPackage]] = field(default_factory=dict)

    async def generate(
        self, image_ref: str, *, sbom_format: str = "spdx-json"
    ) -> SbomDocument:
        pkgs = self.seed_packages.get(
            image_ref,
            [
                SbomPackage(
                    name="python",
                    version="3.12.0",
                    purl="pkg:deb/debian/python3.12@3.12.0",
                )
            ],
        )
        return SbomDocument(
            image_ref=image_ref,
            sbom_format=sbom_format,
            packages=tuple(pkgs),
        )


class SbomGenerator:
    """Generates and optionally writes SBOM files per sandbox image."""

    def __init__(self, backend: SbomBackend | None = None) -> None:
        self._backend: SbomBackend = backend or OfflineSbomBackend()

    async def generate_for_image(
        self,
        image_ref: str,
        *,
        sbom_format: str = "spdx-json",
        output_path: Path | None = None,
    ) -> SbomDocument:
        """Generate SBOM for image_ref and optionally write JSON to output_path."""
        doc = await self._backend.generate(image_ref, sbom_format=sbom_format)
        if output_path is not None:
            await asyncio.to_thread(_write_sbom_file, output_path, doc.to_json())
        return doc


def _write_sbom_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


__all__ = [
    "OfflineSbomBackend",
    "SbomBackend",
    "SbomDocument",
    "SbomGenerator",
    "SbomPackage",
]
