"""Deterministic-first acceptance criteria generator from prompts and templates.

Callers: Task initialization, criteria endpoints, unit tests.
Constraints: Prefers code-checkable criteria; uses llm_judge only as fallback.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import PurePosixPath
from typing import Final

from packages.agent_core.verify.criteria import CriteriaManager
from packages.contracts.common import JsonDict
from packages.contracts.verify import AcceptanceCriteria, CriteriaEditor, CriteriaItem

LLM_JUDGE_CHECKER: Final[str] = "llm_judge"

_TASK_TEMPLATES: Final[dict[str, tuple[tuple[str, str, JsonDict], ...]]] = {
    "python_script": (
        ("Python syntax is valid", "python_syntax", {}),
        ("Ruff lint checks pass", "ruff_clean", {}),
        ("Output file exists", "file_exists", {}),
    ),
    "data_analysis": (
        ("Report file exists and is non-empty", "file_nonempty", {}),
        ("Tabular columns match expected schema", "table_columns", {}),
        ("Numeric calculations pass sanity checks", "math_check", {}),
    ),
    "csv_report": (
        ("CSV file is valid and parseable", "csv_valid", {}),
        ("Expected columns are present", "table_columns", {}),
        ("CSV output is non-empty", "file_nonempty", {}),
    ),
    "web_page": (
        ("HTML structure is valid", "html_valid", {}),
        ("Web asset file exists", "file_exists", {}),
        ("Visual/copy quality meets prompt", LLM_JUDGE_CHECKER, {}),
    ),
    "api_endpoint": (
        ("Python syntax is valid", "python_syntax", {}),
        ("Unit tests pass", "pytest_pass", {}),
        ("JSON response schema is valid", "json_schema", {}),
    ),
    "unit_tests": (
        ("Pytest suite passes", "pytest_pass", {}),
        ("Python syntax is valid", "python_syntax", {}),
        ("Type checks pass", "mypy_clean", {}),
    ),
    "markdown_doc": (
        ("Markdown headings and structure are valid", "markdown_structure", {}),
        ("Document meets minimum word count", "word_count", {"min_words": 50}),
        ("Document is non-empty", "file_nonempty", {}),
    ),
    "json_export": (
        ("JSON output conforms to schema", "json_schema", {}),
        ("Output file exists", "file_exists", {}),
        ("Required keys match regex/pattern", "regex_match", {}),
    ),
    "yaml_config": (
        ("YAML syntax is valid", "yaml_valid", {}),
        ("Config file exists", "file_exists", {}),
        ("Required config keys are present", "regex_match", {}),
    ),
    "sql_query": (
        ("SQL syntax is valid", "sql_syntax", {}),
        ("Query file is non-empty", "file_nonempty", {}),
        ("Target table/column names appear", "regex_match", {}),
    ),
    "research_summary": (
        ("Citations reference verifiable sources", "citation_check", {}),
        ("Markdown structure is valid", "markdown_structure", {}),
        ("Summary synthesis quality", LLM_JUDGE_CHECKER, {}),
    ),
    "code_refactor": (
        ("Pytest suite passes", "pytest_pass", {}),
        ("Ruff lint checks pass", "ruff_clean", {}),
        ("Mypy strict checks pass", "mypy_clean", {}),
    ),
    "bug_fix": (
        ("Regression tests pass", "pytest_pass", {}),
        ("Python syntax is valid", "python_syntax", {}),
        ("Exit code is zero", "exit_code_zero", {}),
    ),
    "spreadsheet_report": (
        ("Workbook/CSV is valid", "csv_valid", {}),
        ("Expected columns are present", "table_columns", {}),
        ("Aggregated totals match math check", "math_check", {}),
    ),
    "presentation_outline": (
        ("Markdown outline structure is valid", "markdown_structure", {}),
        ("Minimum word count met", "word_count", {"min_words": 40}),
        ("Narrative flow and clarity", LLM_JUDGE_CHECKER, {}),
    ),
    "email_draft": (
        ("Draft meets word count bounds", "word_count", {"min_words": 20}),
        ("Required greeting/sign-off pattern", "regex_match", {}),
        ("Tone matches user intent", LLM_JUDGE_CHECKER, {}),
    ),
    "documentation": (
        ("Markdown structure is valid", "markdown_structure", {}),
        ("Documentation file is non-empty", "file_nonempty", {}),
        ("Code examples pass syntax check", "regex_match", {}),
    ),
    "cli_tool": (
        ("CLI command exits with zero", "exit_code_zero", {}),
        ("Python syntax is valid", "python_syntax", {}),
        ("Tests pass", "pytest_pass", {}),
    ),
    "schema_migration": (
        ("SQL syntax is valid", "sql_syntax", {}),
        ("Migration file exists", "file_exists", {}),
        ("Tests pass", "pytest_pass", {}),
    ),
    "chart_generation": (
        ("Image file exists", "file_exists", {}),
        ("Image dimensions meet minimum", "image_dimensions", {}),
        ("Data values match source", "math_check", {}),
    ),
}

_EXT_CHECKERS: Final[dict[str, tuple[str, str]]] = {
    ".py": ("python_syntax", "Attached Python file has valid syntax"),
    ".json": ("json_schema", "Attached JSON file is valid"),
    ".csv": ("csv_valid", "Attached CSV file is valid"),
    ".yaml": ("yaml_valid", "Attached YAML file is valid"),
    ".yml": ("yaml_valid", "Attached YAML file is valid"),
    ".sql": ("sql_syntax", "Attached SQL file has valid syntax"),
    ".html": ("html_valid", "Attached HTML file is valid"),
    ".md": ("markdown_structure", "Attached Markdown file has valid structure"),
}

_SUBJECTIVE_KEYWORDS: Final[tuple[str, ...]] = (
    "tone",
    "creative",
    "persuasive",
    "aesthetic",
    "compelling",
    "engaging",
)


def is_code_checkable(item: CriteriaItem) -> bool:
    """Return True if the criterion uses a deterministic code checker."""
    return item.checker != LLM_JUDGE_CHECKER


class CriteriaGenerator:
    """Generates code-checkable AcceptanceCriteria with llm_judge only as fallback."""

    def generate(
        self,
        task_id: str,
        user_prompt: str,
        *,
        task_type: str | None = None,
        attached_files: Sequence[str] = (),
    ) -> AcceptanceCriteria:
        """Build AcceptanceCriteria from prompt, task_type template, and files."""
        items: list[CriteriaItem] = []
        seen_checkers: set[str] = set()

        def _add(text: str, checker: str, params: JsonDict | None = None) -> None:
            idx = len(items) + 1
            items.append(
                CriteriaItem(
                    id=f"crit_{idx}",
                    text=text,
                    checker=checker,
                    required=True,
                    params=params or {},
                    edited_by=CriteriaEditor.agent,
                    locked=False,
                )
            )
            seen_checkers.add(checker)

        if task_type and task_type in _TASK_TEMPLATES:
            for text, checker, params in _TASK_TEMPLATES[task_type]:
                _add(text, checker, dict(params))

        for file_path in attached_files:
            ext = PurePosixPath(file_path).suffix.lower()
            if ext in _EXT_CHECKERS:
                checker, desc = _EXT_CHECKERS[ext]
                _add(f"{desc}: {file_path}", checker, {"path": file_path})
            else:
                _add(
                    f"Attached file exists: {file_path}",
                    "file_exists",
                    {"path": file_path},
                )

        lowered = user_prompt.lower()
        if "test" in lowered and "pytest_pass" not in seen_checkers:
            _add("Automated tests pass", "pytest_pass")
        if "json" in lowered and "json_schema" not in seen_checkers:
            _add("JSON output is valid", "json_schema")
        if "csv" in lowered and "csv_valid" not in seen_checkers:
            _add("CSV output is valid", "csv_valid")
        if (
            any(kw in lowered for kw in ("cite", "citation", "source"))
            and "citation_check" not in seen_checkers
        ):
            _add("Claims are backed by citations", "citation_check")

        if not items:
            _add("Deliverable file exists and is non-empty", "file_nonempty")
            _add("Output matches prompt requirements", "regex_match")

        if (
            any(kw in lowered for kw in _SUBJECTIVE_KEYWORDS)
            and LLM_JUDGE_CHECKER not in seen_checkers
        ):
            _add("Subjective quality aligns with prompt", LLM_JUDGE_CHECKER)

        return CriteriaManager.create(task_id, items, updated_by=CriteriaEditor.agent)


__all__ = ["CriteriaGenerator", "LLM_JUDGE_CHECKER", "is_code_checkable"]
