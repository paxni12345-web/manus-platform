"""Unit tests for SbomGenerator writing SBOM JSON files offline."""

from __future__ import annotations

import json
from pathlib import Path

from packages.sandbox.image.sbom import (
    OfflineSbomBackend,
    SbomGenerator,
    SbomPackage,
)


async def test_sbom_generator_writes_valid_json_file(tmp_path: Path) -> None:
    pkg = SbomPackage(
        name="openssl", version="3.0.13", purl="pkg:deb/debian/openssl@3.0.13"
    )
    backend = OfflineSbomBackend(seed_packages={"manus/sandbox:v1": [pkg]})
    gen = SbomGenerator(backend=backend)
    out = tmp_path / "sboms" / "sandbox.spdx.json"

    doc = await gen.generate_for_image(
        "manus/sandbox:v1", sbom_format="spdx-json", output_path=out
    )
    assert doc.image_ref == "manus/sandbox:v1"
    assert out.exists()
    parsed = json.loads(out.read_text(encoding="utf-8"))
    assert parsed["image"] == "manus/sandbox:v1"
    assert parsed["format"] == "spdx-json"
    assert parsed["packages"] == [
        {
            "name": "openssl",
            "version": "3.0.13",
            "purl": "pkg:deb/debian/openssl@3.0.13",
        }
    ]
