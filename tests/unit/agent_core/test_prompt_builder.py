"""Unit tests for packages/agent_core/prompt_builder.py.

Covers: Loading all prompt templates, substituting all variables in system.md with
zero remaining {PLACEHOLDER} tokens, deterministic toolset sorting, and error checks.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from packages.agent_core.prompt_builder import (
    KNOWN_PROMPT_NAMES,
    PromptBuilder,
    build_system_prompt,
    find_unresolved_placeholders,
    format_toolset_summary,
    load_prompt_template,
    render_template,
)
from packages.contracts.task import TaskMode
from packages.contracts.tool import RiskLevel, ToolSpec


def _spec(name: str) -> ToolSpec:
    return ToolSpec(
        name=name,
        description=f"Tool {name}",
        json_schema={"type": "object", "properties": {}},
        risk=RiskLevel.low,
    )


def test_all_known_prompts_load_cleanly() -> None:
    """Every prompt template in packages/agent_core/prompts/*.md loads non-empty."""
    builder = PromptBuilder(agent_name="ManusTest")
    for name in sorted(KNOWN_PROMPT_NAMES):
        content = builder.load(name)
        assert len(content) > 40
    assert "Planner" in builder.build_planner() or "แผน" in builder.build_planner()
    assert (
        "Reflector" in builder.build_reflector() or "ทบทวน" in builder.build_reflector()
    )
    assert (
        "Compaction" in builder.build_compaction()
        or "สรุป" in builder.build_compaction()
    )
    assert (
        "Finish" in builder.build_finish_report()
        or "ปิดงาน" in builder.build_finish_report()
    )


def test_build_system_prompt_leaves_no_unresolved_placeholders() -> None:
    """build_system_prompt fills {AGENT_NAME}, date, mode, language, and toolset."""
    tools = [_spec("web_search"), _spec("file_read"), _spec("shell_exec")]
    rendered = build_system_prompt(
        agent_name="ManusAgent",
        current_date=date(2026, 11, 15),
        mode=TaskMode.deep,
        user_text="Please analyze the repository architecture in detail.",
        tools=tools,
        include_tool_guidelines=True,
        include_safety=True,
    )
    assert find_unresolved_placeholders(rendered) == []
    assert "ManusAgent" in rendered
    assert "2026-11-15" in rendered
    assert "deep" in rendered
    assert "en" in rendered
    assert "file_read, shell_exec, web_search" in rendered


def test_toolset_summary_is_deterministically_sorted() -> None:
    """Tool names are sorted alphabetically so prompt cache prefixes never drift."""
    t1 = [_spec("shell_exec"), _spec("browser_view"), _spec("ask_user")]
    t2 = [_spec("ask_user"), _spec("shell_exec"), _spec("browser_view")]
    assert format_toolset_summary(t1) == "ask_user, browser_view, shell_exec"
    assert format_toolset_summary(t1) == format_toolset_summary(t2)
    assert format_toolset_summary([]) == "none"


def test_unresolved_placeholder_and_invalid_template_raise() -> None:
    """render_template rejects missing vars and load_prompt_template blocks '../'."""
    with pytest.raises(ValueError, match="Unresolved prompt placeholders"):
        render_template("Hello {AGENT_NAME} on {MISSING_VAR}", {"AGENT_NAME": "Manus"})

    with pytest.raises(ValueError, match="Invalid prompt template name"):
        load_prompt_template("../secret")

    with pytest.raises(FileNotFoundError):
        load_prompt_template(
            "nonexistent_prompt_xyz", prompts_dir=Path(__file__).parent
        )
