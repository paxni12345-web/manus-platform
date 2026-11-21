"""Unit tests for SkillManifest, SkillPermissions, and SkillInstallResult.

Target: packages/contracts/skill.py.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.skill import (
    SkillInstallResult,
    SkillManifest,
    SkillPermissions,
    SkillSource,
)


def test_skill_manifest_kebab_case_and_empty_permissions() -> None:
    """SkillManifest enforces kebab-case name, 64-hex sha256, and allows empty perms."""
    digest = "A" * 64
    manifest = SkillManifest(
        name="thai-pdf-report",
        description="Generate Thai PDF reports with proper shaping.",
        triggers=["pdf", "thai report"],
        permissions=SkillPermissions(),
        files=["SKILL.md", "scripts/render.py"],
        sha256=digest,
    )
    assert manifest.sha256 == "a" * 64
    assert manifest.permissions.tools == []

    res = SkillInstallResult(
        ok=True,
        name=manifest.name,
        version=manifest.version,
        source=SkillSource.builtin,
        sha256=manifest.sha256,
    )
    assert res.source == SkillSource.builtin


def test_skill_manifest_rejects_invalid_name_description_or_sha() -> None:
    """Invalid kebab-case names, >500 char descriptions, or bad sha256 are rejected."""
    valid_sha = "0" * 64
    for bad_name in ["ThaiReport", "thai_report", "-leading", "trailing-", "a--b"]:
        with pytest.raises(ValidationError):
            SkillManifest(name=bad_name, description="desc", sha256=valid_sha)

    with pytest.raises(ValidationError):
        SkillManifest(name="good-name", description="x" * 501, sha256=valid_sha)

    with pytest.raises(ValidationError):
        SkillManifest(name="good-name", description="ok", sha256="not-hex")
