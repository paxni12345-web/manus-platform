"""Skill quality linter checking description clarity, permissions, sizes, and links.

Callers: skills authoring CLI, scripts/check_skills.py, and unit tests.
Constraints: Imports only packages.contracts and packages.skills; <= 300 LOC.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from packages.contracts.errors import AppError
from packages.skills.manifest import parse_skill_md
from packages.skills.validator import validate_skill_files

_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
_VAGUE_WORDS = frozenset({"todo", "tbd", "placeholder", "helper", "misc", "test"})


@dataclass(frozen=True, slots=True)
class LintIssue:
    """Single lint finding on a skill directory."""

    code: str
    severity: str
    message: str


@dataclass(frozen=True, slots=True)
class SkillLintReport:
    """Aggregated lint result for a skill."""

    ok: bool
    issues: list[LintIssue] = field(default_factory=list)


def lint_skill(
    skill_dir: Path,
    *,
    max_file_bytes: int = 512 * 1024,
    min_description_chars: int = 20,
) -> SkillLintReport:
    """Run static quality and safety checks on a skill directory."""
    issues: list[LintIssue] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return SkillLintReport(
            ok=False,
            issues=[LintIssue("MISSING_SKILL_MD", "error", "SKILL.md is missing")],
        )

    raw_files: dict[str, bytes] = {}
    for p in sorted(skill_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(skill_dir).as_posix()
        data = p.read_bytes()
        if len(data) > max_file_bytes:
            issues.append(
                LintIssue(
                    "FILE_TOO_LARGE",
                    "error",
                    f"File {rel!r} is {len(data)} bytes (max {max_file_bytes})",
                )
            )
        raw_files[rel] = data

    try:
        manifest, body = parse_skill_md(
            skill_md.read_text(encoding="utf-8"),
            files=sorted(raw_files),
        )
        validate_skill_files(raw_files, manifest)
    except AppError as exc:
        issues.append(LintIssue(exc.code.value, "error", exc.message))
        return SkillLintReport(ok=False, issues=issues)

    desc_clean = manifest.description.strip()
    if len(desc_clean) < min_description_chars or desc_clean.lower() in _VAGUE_WORDS:
        issues.append(
            LintIssue(
                "VAGUE_DESCRIPTION",
                "error",
                f"Description is too short or vague: {desc_clean!r}",
            )
        )

    if "*" in manifest.permissions.tools or "*" in manifest.permissions.network:
        issues.append(
            LintIssue(
                "EXCESSIVE_PERMISSIONS",
                "error",
                "Wildcard '*' permissions are not allowed in skill manifests",
            )
        )

    for match in _LINK_RE.finditer(body):
        target = match.group(1).strip()
        if not target or target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        rel_target = target.split("#", 1)[0]
        if rel_target and not (skill_dir / rel_target).exists():
            issues.append(
                LintIssue(
                    "BROKEN_LINK",
                    "error",
                    f"Broken relative link in SKILL.md: {target!r}",
                )
            )

    return SkillLintReport(ok=len(issues) == 0, issues=issues)


__all__ = ["LintIssue", "SkillLintReport", "lint_skill"]
