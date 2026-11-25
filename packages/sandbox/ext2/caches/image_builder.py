"""Cached task image builder that requires a passing security scan before use."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from packages.sandbox.ext2.caches.image_scanner import ImageScanner, ScanReport


class ImageRejectedError(RuntimeError):
    """Raised when a built or cached image fails the security/license scan."""


@dataclass(frozen=True, slots=True)
class ImageBuildRequest:
    """Specification for a task-specific sandbox container image."""

    base_image: str
    packages: tuple[str, ...]
    denied_licenses: frozenset[str] = frozenset({"GPL-3.0", "AGPL-3.0"})


@dataclass(frozen=True, slots=True)
class BuiltImage:
    """Cached and scan-verified container image."""

    image_tag: str
    cache_key: str
    packages: tuple[str, ...]
    scan_report: ScanReport
    from_cache: bool


class ImageBuilder:
    """Build and cache task-specific images, gating usage on ImageScanner."""

    def __init__(self, scanner: ImageScanner) -> None:
        self._scanner = scanner
        self._cache: dict[str, BuiltImage] = {}

    def build_and_verify(self, request: ImageBuildRequest) -> BuiltImage:
        """Return a cached or newly built image only if its scan passes."""
        sorted_pkgs = tuple(sorted(p.lower() for p in request.packages))
        raw_key = f"{request.base_image}|{'|'.join(sorted_pkgs)}"
        cache_key = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:16]
        image_tag = f"ext2-img:{cache_key}"

        cached = self._cache.get(cache_key)
        if cached is not None:
            report = self._scanner.scan(
                image_tag,
                sorted_pkgs,
                denied_licenses=request.denied_licenses,
            )
            if not report.passed:
                raise ImageRejectedError(
                    f"Cached image {image_tag} failed security scan"
                )
            return BuiltImage(
                image_tag=cached.image_tag,
                cache_key=cached.cache_key,
                packages=cached.packages,
                scan_report=report,
                from_cache=True,
            )

        report = self._scanner.scan(
            image_tag,
            sorted_pkgs,
            denied_licenses=request.denied_licenses,
        )
        if not report.passed:
            raise ImageRejectedError(
                f"Image {image_tag} failed security/license scan and cannot be used"
            )

        built = BuiltImage(
            image_tag=image_tag,
            cache_key=cache_key,
            packages=sorted_pkgs,
            scan_report=report,
            from_cache=False,
        )
        self._cache[cache_key] = built
        return built
