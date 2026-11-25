"""CI validator for builtin skills: SKILL.md, scripts, lint, and unique names.

Usage:
    python scripts/check_skills.py --root packages/skills/builtin
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from packages.contracts.errors import AppError
from packages.skills.authoring.linter import lint_skill
from packages.skills.manifest import parse_skill_md
from packages.skills.validator import validate_skill_files

_KEBAB_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


@dataclass(frozen=True, slots=True)
class SkillsCheckReport:
    """Validation report across discovered skills."""

    checked: int
    failures: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Return True when all checked skills passed."""
        return len(self.failures) == 0


def check_skills(root_dir: Path) -> SkillsCheckReport:
    """Validate every skill directory under root_dir."""
    if not root_dir.exists() or not root_dir.is_dir():
        return SkillsCheckReport(checked=0, failures=[])

    failures: list[str] = []
    seen_names: set[str] = set()
    skill_mds = sorted(root_dir.rglob("SKILL.md"))

    for skill_md in skill_mds:
        skill_dir = skill_md.parent
        raw_files: dict[str, bytes] = {
            p.relative_to(skill_dir).as_posix(): p.read_bytes()
            for p in sorted(skill_dir.rglob("*"))
            if p.is_file()
        }

        try:
            manifest, _ = parse_skill_md(
                raw_files["SKILL.md"].decode("utf-8"),
                files=sorted(raw_files),
            )
            validate_skill_files(raw_files, manifest)
        except AppError as exc:
            failures.append(f"{skill_dir.name}: {exc.message}")
            continue

        if not _KEBAB_RE.fullmatch(manifest.name):
            failures.append(
                f"{skill_dir.name}: invalid non-kebab name {manifest.name!r}"
            )

        if manifest.name in seen_names:
            failures.append(f"{skill_dir.name}: duplicate skill name {manifest.name!r}")
        seen_names.add(manifest.name)

        for declared in manifest.files:
            if not (skill_dir / declared).is_file():
                failures.append(f"{manifest.name}: declared file missing: {declared!r}")

        lint = lint_skill(skill_dir)
        if not lint.ok:
            for issue in lint.issues:
                failures.append(f"{manifest.name}: {issue.code}: {issue.message}")

    return SkillsCheckReport(checked=len(skill_mds), failures=failures)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for CI skill verification."""
    parser = argparse.ArgumentParser(description="Validate skill directories")
    parser.add_argument(
        "--root",
        default="packages/skills/builtin",
        help="Root directory of skills",
    )
    ns = parser.parse_args(argv)
    report = check_skills(Path(ns.root))
    if not report.ok:
        for failure in report.failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1
    print(f"OK: {report.checked} skill(s) verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
