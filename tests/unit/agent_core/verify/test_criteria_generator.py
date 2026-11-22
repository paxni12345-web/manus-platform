"""Unit tests for CriteriaGenerator across 20 sample task types."""

from __future__ import annotations

import pytest

from packages.agent_core.verify.criteria_generator import (
    LLM_JUDGE_CHECKER,
    CriteriaGenerator,
    is_code_checkable,
)

SAMPLE_TASKS: list[tuple[str, str, tuple[str, ...]]] = [
    ("python_script", "Write a python script to parse logs", ("parse.py",)),
    ("data_analysis", "Analyze sales metrics in CSV", ("sales.csv",)),
    ("csv_report", "Generate a quarterly CSV report", ("report.csv",)),
    ("web_page", "Build an aesthetic landing page", ("index.html",)),
    ("api_endpoint", "Create a JSON API endpoint with tests", ("api.py",)),
    ("unit_tests", "Write pytest unit tests for billing", ("test_billing.py",)),
    ("markdown_doc", "Write a markdown guide for onboarding", ("guide.md",)),
    ("json_export", "Export user records to JSON", ("users.json",)),
    ("yaml_config", "Create deployment YAML config", ("deploy.yaml",)),
    ("sql_query", "Write SQL query for active users", ("query.sql",)),
    ("research_summary", "Summarize AI safety papers with citations", ("summary.md",)),
    ("code_refactor", "Refactor payment module cleanly", ("payment.py",)),
    ("bug_fix", "Fix crash in CLI parser and add test", ("cli.py",)),
    ("spreadsheet_report", "Produce financial spreadsheet summary", ("fin.csv",)),
    ("presentation_outline", "Draft engaging presentation outline", ("slides.md",)),
    ("email_draft", "Draft a polite and persuasive email", ()),
    ("documentation", "Update API documentation", ("README.md",)),
    ("cli_tool", "Build a CLI tool with exit codes", ("tool.py",)),
    ("schema_migration", "Create SQL schema migration", ("001_init.sql",)),
    ("chart_generation", "Generate revenue bar chart", ("chart.png",)),
]


def test_twenty_sample_task_types_exceed_seventy_percent_code_checkable() -> None:
    generator = CriteriaGenerator()
    total_items = 0
    code_checkable_items = 0

    for idx, (task_type, prompt, files) in enumerate(SAMPLE_TASKS):
        criteria = generator.generate(
            f"task_{idx}",
            prompt,
            task_type=task_type,
            attached_files=files,
        )
        assert len(criteria.items) >= 2
        total_items += len(criteria.items)
        code_checkable_items += sum(
            1 for item in criteria.items if is_code_checkable(item)
        )

    ratio = code_checkable_items / total_items
    assert len(SAMPLE_TASKS) == 20
    assert ratio >= 0.70, f"Expected >= 70% code-checkable, got {ratio:.2%}"


@pytest.mark.parametrize(
    "ext,expected_checker", [(".py", "python_syntax"), (".json", "json_schema")]
)
def test_attached_files_infer_deterministic_checkers(
    ext: str, expected_checker: str
) -> None:
    generator = CriteriaGenerator()
    criteria = generator.generate(
        "task_ext",
        "Check attached artifact",
        attached_files=(f"artifact{ext}",),
    )
    checkers = {item.checker for item in criteria.items}
    assert expected_checker in checkers
    assert LLM_JUDGE_CHECKER not in checkers


def test_subjective_prompt_adds_llm_judge_only_as_fallback() -> None:
    generator = CriteriaGenerator()
    criteria = generator.generate(
        "task_subj",
        "Write a creative and compelling product pitch",
    )
    checkers = [item.checker for item in criteria.items]
    assert LLM_JUDGE_CHECKER in checkers
    assert any(c != LLM_JUDGE_CHECKER for c in checkers)
