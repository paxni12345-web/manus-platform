"""Skill directory scaffolder generating SKILL.md, run.py, and unit test.

Callers: CLI skill authoring tools and unit tests.
Constraints: Generated skills must pass parse_skill_md and validate_skill_files.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

import yaml

from packages.contracts.errors import AppError, ErrorCode
from packages.skills.manifest import parse_skill_md
from packages.skills.validator import validate_skill_files

_KEBAB_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def scaffold_skill(
    target_dir: Path,
    name: str,
    description: str,
    *,
    triggers: Sequence[str] = (),
    tools: Sequence[str] = (),
    include_run_py: bool = True,
) -> Path:
    """Create a valid skill directory with SKILL.md, run.py, and test file."""
    if not _KEBAB_RE.fullmatch(name):
        raise AppError(
            ErrorCode.SKILL_INVALID_MANIFEST,
            f"Skill name must be kebab-case, got {name!r}",
        )
    if not description.strip() or len(description) > 500:
        raise AppError(
            ErrorCode.SKILL_INVALID_MANIFEST,
            "Skill description must be 1..500 characters",
        )

    skill_dir = target_dir / name
    skill_dir.mkdir(parents=True, exist_ok=True)

    rel_files = ["SKILL.md"]
    if include_run_py:
        rel_files.append("run.py")
    test_rel = f"tests/test_{name.replace('-', '_')}.py"
    rel_files.append(test_rel)

    frontmatter = {
        "name": name,
        "description": description.strip(),
        "version": "1.0.0",
        "triggers": list(triggers) or [name.replace("-", " ")],
        "permissions": {"tools": list(tools), "network": [], "connectors": []},
        "files": rel_files,
    }
    yaml_text = yaml.safe_dump(frontmatter, sort_keys=False, allow_unicode=True).strip()
    skill_md_text = (
        f"---\n{yaml_text}\n---\n\n"
        f"# {name}\n\n"
        f"{description.strip()}\n\n"
        "## Usage\n\n"
        "Follow the instructions in this skill when triggered.\n"
    )
    (skill_dir / "SKILL.md").write_text(skill_md_text, encoding="utf-8")

    file_bytes: dict[str, bytes] = {"SKILL.md": skill_md_text.encode("utf-8")}
    if include_run_py:
        run_code = (
            '"""Skill entrypoint."""\n\n'
            "from __future__ import annotations\n\n\n"
            "def run(payload: dict[str, object]) -> dict[str, object]:\n"
            '    """Execute the skill action."""\n'
            '    return {"ok": True, "payload": payload}\n'
        )
        (skill_dir / "run.py").write_text(run_code, encoding="utf-8")
        file_bytes["run.py"] = run_code.encode("utf-8")

    test_path = skill_dir / test_rel
    test_path.parent.mkdir(parents=True, exist_ok=True)
    test_code = (
        f'"""Tests for {name} skill."""\n\n'
        "from __future__ import annotations\n\n\n"
        "def test_placeholder() -> None:\n"
        "    assert True\n"
    )
    test_path.write_text(test_code, encoding="utf-8")
    file_bytes[test_rel] = test_code.encode("utf-8")

    manifest, _ = parse_skill_md(skill_md_text, files=sorted(file_bytes))
    validate_skill_files(file_bytes, manifest)
    return skill_dir


__all__ = ["scaffold_skill"]
