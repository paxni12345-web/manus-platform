"""Read-only internal package mirror for pip, npm, and apt without public egress."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class PackageEcosystem(StrEnum):
    """Supported package ecosystems in the internal read-only mirror."""

    pip = "pip"
    npm = "npm"
    apt = "apt"


class PackageNotMirroredError(LookupError):
    """Raised when a requested package is absent from the internal mirror."""


@dataclass(frozen=True, slots=True)
class MirrorPackage:
    """Cached package artifact metadata served from internal mirror."""

    ecosystem: PackageEcosystem
    name: str
    version: str
    sha256: str
    mirror_url: str


class PackageMirror:
    """Read-only internal package mirror avoiding external network egress."""

    def __init__(self, mirror_base_url: str = "http://mirror.internal") -> None:
        self.mirror_base_url = mirror_base_url.rstrip("/")
        self._catalog: dict[tuple[PackageEcosystem, str], list[MirrorPackage]] = {}

    def seed(
        self,
        ecosystem: PackageEcosystem,
        name: str,
        version: str,
        sha256: str,
    ) -> MirrorPackage:
        """Populate an internal mirror entry (admin/sync operation)."""
        key = (ecosystem, name.lower())
        pkg = MirrorPackage(
            ecosystem=ecosystem,
            name=name.lower(),
            version=version,
            sha256=sha256,
            mirror_url=f"{self.mirror_base_url}/{ecosystem.value}/{name.lower()}/{version}",
        )
        self._catalog.setdefault(key, []).append(pkg)
        return pkg

    def resolve(
        self,
        ecosystem: PackageEcosystem,
        name: str,
        *,
        version: str | None = None,
    ) -> MirrorPackage:
        """Resolve a package from the internal mirror without external network."""
        entries = self._catalog.get((ecosystem, name.lower()), [])
        if not entries:
            raise PackageNotMirroredError(
                f"{ecosystem.value}:{name} is not in the internal mirror"
            )
        if version is None:
            return entries[-1]
        for entry in entries:
            if entry.version == version:
                return entry
        raise PackageNotMirroredError(
            f"{ecosystem.value}:{name}=={version} is not in the internal mirror"
        )

    def install(
        self,
        ecosystem: PackageEcosystem,
        packages: list[str],
    ) -> list[MirrorPackage]:
        """Resolve all requested packages strictly from internal mirror."""
        return [self.resolve(ecosystem, name) for name in packages]
