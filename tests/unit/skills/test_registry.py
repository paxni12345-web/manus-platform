"""Unit tests for packages/skills/registry.py."""

from __future__ import annotations

from packages.contracts.skill import SkillManifest, SkillSource
from packages.skills.registry import SkillRegistry


def test_registry_precedence_org_over_user_over_builtin() -> None:
    reg = SkillRegistry()
    sha = "a" * 64
    reg.register(
        SkillManifest(name="pdf", description="builtin pdf", sha256=sha),
        SkillSource.builtin,
    )
    reg.register(
        SkillManifest(name="pdf", description="user pdf", sha256=sha),
        SkillSource.user,
    )
    reg.register(
        SkillManifest(name="pdf", description="org pdf", sha256=sha),
        SkillSource.org,
    )

    effective = reg.get("pdf")
    assert effective is not None
    assert effective.source == SkillSource.org
    assert effective.manifest.description == "org pdf"
    assert len(reg.list_effective()) == 1
