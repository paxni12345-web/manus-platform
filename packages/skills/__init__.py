"""Skills subsystem: progressive disclosure, validation, signing, and installation.

Callers: apps/api, apps/worker, packages/agent_core, and unit tests.
Constraints: Exposes SkillService facade and core skill contracts; <= 280 LOC.
"""

from __future__ import annotations

from pathlib import Path

from packages.contracts.org import OrgPolicy
from packages.contracts.skill import SkillInstallResult, SkillManifest, SkillSource
from packages.skills.installer import SkillInstaller
from packages.skills.loader import SkillLoader, SkillSummary
from packages.skills.matcher import MatchedSkill, SkillMatcher
from packages.skills.registry import RegisteredSkill, SkillRegistry
from packages.skills.usage_tracker import SkillUsageTracker


class SkillService:
    """Facade coordinating skill loading, matching, and installation."""

    def __init__(
        self,
        install_root: Path | None = None,
        registry: SkillRegistry | None = None,
    ) -> None:
        self.registry = registry or SkillRegistry()
        self.loader = SkillLoader(self.registry)
        self.matcher = SkillMatcher()
        self.tracker = SkillUsageTracker()
        self._installer = SkillInstaller(install_root) if install_root else None

    def list_summaries(self) -> list[SkillSummary]:
        """Return compact summaries for all enabled skills."""
        return self.loader.get_context_summaries()

    def match_for_prompt(self, prompt: str, *, limit: int = 5) -> list[MatchedSkill]:
        """Rank relevant skills for a task prompt."""
        return self.matcher.rank(prompt, self.list_summaries(), limit=limit)

    def install_bundle(
        self,
        files: dict[str, bytes],
        *,
        expected_sha256: str,
        source: SkillSource = SkillSource.user,
        policy: OrgPolicy | None = None,
    ) -> SkillInstallResult:
        """Install a verified skill bundle if install_root was configured."""
        if self._installer is None:
            raise ValueError("SkillService configured without install_root")
        return self._installer.install(
            files,
            expected_sha256=expected_sha256,
            source=source,
            policy=policy,
        )


__all__ = [
    "MatchedSkill",
    "RegisteredSkill",
    "SkillInstaller",
    "SkillLoader",
    "SkillManifest",
    "SkillMatcher",
    "SkillRegistry",
    "SkillService",
    "SkillSource",
    "SkillSummary",
    "SkillUsageTracker",
]
