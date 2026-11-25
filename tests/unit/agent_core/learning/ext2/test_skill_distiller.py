"""Unit tests for skill_distiller verifying skills validator compliance."""

from __future__ import annotations

from packages.agent_core.learning.ext2.skill_distiller import distill_skill
from packages.agent_core.learning.ext2.trace_abstractor import abstract_trace
from packages.skills.validator import validate_skill_files


def test_distill_skill_passes_skills_validator() -> None:
    t1 = abstract_trace(
        {
            "task_id": "run_1",
            "goal": "Export weekly sales summary to CSV",
            "steps": [
                {"action": "query_sales", "tool": "sql_read", "outcome": "ok"},
                {"action": "write_csv", "tool": "file_write", "outcome": "ok"},
            ],
        }
    )
    draft = distill_skill([t1], name="Weekly Sales CSV")
    assert draft.manifest.name == "weekly-sales-csv"
    assert "SKILL.md" in draft.files
    assert "scripts/run.py" in draft.files
    validate_skill_files(draft.files, draft.manifest)
