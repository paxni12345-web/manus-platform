"""Unit tests for SBOM generation."""

from __future__ import annotations

import json

from packages.security.ext2.supply_chain.sbom import (
    SbomComponent,
    generate_sbom,
    sbom_to_json,
)


def test_sbom_is_complete_and_readable() -> None:
    doc = generate_sbom(
        "sandbox-python:3.12",
        [
            SbomComponent(
                name="pydantic", version="2.10.0", source="pypi", license="MIT"
            ),
            SbomComponent(
                name="httpx", version="0.28.0", source="pypi", license="BSD-3-Clause"
            ),
        ],
    )
    assert doc.target == "sandbox-python:3.12"
    assert [c.name for c in doc.components] == ["httpx", "pydantic"]

    parsed = json.loads(sbom_to_json(doc))
    assert parsed["target"] == "sandbox-python:3.12"
    assert len(parsed["components"]) == 2
