"""Tests for internal read-only package mirror."""

from __future__ import annotations

import pytest

from packages.sandbox.ext2.caches.package_mirror import (
    PackageEcosystem,
    PackageMirror,
    PackageNotMirroredError,
)


def test_popular_packages_install_from_internal_mirror_without_egress() -> None:
    mirror = PackageMirror("http://mirror.internal")
    mirror.seed(PackageEcosystem.pip, "requests", "2.32.3", "sha256-req")
    mirror.seed(PackageEcosystem.pip, "pydantic", "2.10.0", "sha256-pyd")

    installed = mirror.install(PackageEcosystem.pip, ["requests", "pydantic"])
    assert len(installed) == 2
    assert all(
        pkg.mirror_url.startswith("http://mirror.internal/") for pkg in installed
    )

    with pytest.raises(PackageNotMirroredError):
        mirror.install(PackageEcosystem.pip, ["unmirrored-pkg"])
