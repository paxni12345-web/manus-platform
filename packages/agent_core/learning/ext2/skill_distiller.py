"""Distill recurring abstract traces into valid SkillManifest + files drafts.

Callers: learning_worker.
Constraints: Output passes packages.skills.validator.validate_skill_files; <= 300 LOC.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from packages.agent_core.learning.ext2.privacy_scrub import scrub_text
from packages.agent_core.learning.ext2.trace_abstractor import AbstractTrace
from packages.contracts.skill import SkillManifest, SkillPermissions
from packages.skills.validator import validate_skill_files


@dataclass(frozen=True)
class SkillDraft:
    """Generated skill draft ready for validation and user review."""

    manifest: SkillManifest
    files: dict[str, bytes]
    source_runs: list[str]


def _to_kebab_case(raw: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")
    return (cleaned[:60].strip("-")) or "learned-skill"


def distill_skill(
    traces: list[AbstractTrace],
    *,
    name: str,
    description: str | None = None,
) -> SkillDraft:
    """Distill a list of AbstractTraces into a validated SkillDraft."""
    if not traces:
        raise ValueError("At least one trace is required to distill a skill")

    kebab_name = _to_kebab_case(name)
    desc = scrub_text(description or traces[0].goal_summary)[:500] or "Learned skill"

    step_lines: list[str] = []
    tools: set[str] = set()
    for step in traces[0].steps:
        step_lines.append(f"{step.index + 1}. `{step.action}` (tool: `{step.tool}`)")
        if step.tool and step.tool != "unknown":
            tools.add(step.tool)

    skill_md = (
        f"---\nname: {kebab_name}\ndescription: {desc}\n---\n\n"
        f"# {kebab_name}\n\n"
        "## Steps\n" + ("\n".join(step_lines) or "1. Execute task") + "\n"
    ).encode()

    helper_py = (
        '"""Generated helper script for learned skill."""\n\n'
        "from __future__ import annotations\n\n\n"
        "def describe_steps() -> list[str]:\n"
        f"    return {[s.action for s in traces[0].steps]!r}\n"
    ).encode()

    files: dict[str, bytes] = {
        "SKILL.md": skill_md,
        "scripts/run.py": helper_py,
    }
    digest = hashlib.sha256(skill_md + helper_py).hexdigest()

    manifest = SkillManifest(
        name=kebab_name,
        description=desc,
        version="0.1.0",
        triggers=[kebab_name.replace("-", " ")],
        permissions=SkillPermissions(tools=sorted(tools)),
        files=sorted(files.keys()),
        sha256=digest,
    )
    validate_skill_files(files, manifest)
    return SkillDraft(
        manifest=manifest,
        files=files,
        source_runs=[t.task_id for t in traces],
    )


__all__ = ["SkillDraft", "distill_skill"]
