"""SBOM generator for skills, sandbox images, and installed packages."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import UtcDateTime, utc_now


class SbomComponent(BaseModel):
    """Single dependency component in a Software Bill of Materials."""

    model_config = ConfigDict(frozen=True)

    name: str
    version: str
    source: str
    sha256: str = ""
    license: str = "unknown"


class SbomDocument(BaseModel):
    """Structured SBOM document for a skill, container image, or sandbox."""

    model_config = ConfigDict(frozen=True)

    target: str
    components: tuple[SbomComponent, ...]
    generated_at: UtcDateTime = Field(default_factory=utc_now)


def generate_sbom(target: str, components: Sequence[SbomComponent]) -> SbomDocument:
    """Build a deterministic SBOM document sorted by component name and version."""
    ordered = tuple(sorted(components, key=lambda c: (c.name.lower(), c.version)))
    return SbomDocument(target=target, components=ordered)


def sbom_to_json(doc: SbomDocument) -> str:
    """Serialize an SbomDocument to readable JSON."""
    return doc.model_dump_json(indent=2)
