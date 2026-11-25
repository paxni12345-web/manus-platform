"""Tests for cached image builder and scan gating."""

from __future__ import annotations

import pytest

from packages.sandbox.ext2.caches.image_builder import (
    ImageBuilder,
    ImageBuildRequest,
    ImageRejectedError,
)
from packages.sandbox.ext2.caches.image_scanner import (
    FindingSeverity,
    ImageScanner,
    ScanFinding,
)


def test_image_failing_scan_is_rejected_and_not_cached() -> None:
    scanner = ImageScanner(
        advisories={
            "badpkg": [
                ScanFinding(
                    package="badpkg",
                    severity=FindingSeverity.critical,
                    advisory_id="CVE-2026-0001",
                )
            ]
        }
    )
    builder = ImageBuilder(scanner)

    with pytest.raises(ImageRejectedError):
        builder.build_and_verify(
            ImageBuildRequest(base_image="python:3.12", packages=("badpkg",))
        )

    good = builder.build_and_verify(
        ImageBuildRequest(base_image="python:3.12", packages=("httpx", "pydantic"))
    )
    assert good.from_cache is False
    cached = builder.build_and_verify(
        ImageBuildRequest(base_image="python:3.12", packages=("pydantic", "httpx"))
    )
    assert cached.from_cache is True
    assert cached.cache_key == good.cache_key
