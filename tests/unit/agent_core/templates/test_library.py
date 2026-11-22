"""Unit tests for packages/agent_core/templates/library.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.agent_core.templates.library import (
    TemplateLibrary,
    TemplateLoadError,
    load_template_file,
)


def test_library_loads_all_12_builtin_templates_and_rejects_malformed(
    tmp_path: Path,
) -> None:
    lib = TemplateLibrary()
    all_tpls = lib.list_all()
    assert len(all_tpls) == 12
    assert {t.id for t in all_tpls} == {
        "bug_fix",
        "code_review",
        "competitor_matrix",
        "data_dashboard",
        "landing_page",
        "lesson_plan",
        "market_analysis",
        "meeting_notes",
        "presentation",
        "research_report",
        "resume_review",
        "travel_plan",
    }

    bad_yaml = tmp_path / "bad.yaml"
    bad_yaml.write_text(
        "id: broken\nprompt: 'Use {{undeclared_var}}'\n", encoding="utf-8"
    )
    with pytest.raises(TemplateLoadError):
        load_template_file(bad_yaml)
