"""Unit tests for format_checks."""

from __future__ import annotations

from packages.agent_core.verify.format_checks import (
    FormatSpec,
    check_format,
    detect_language,
)
from packages.contracts.verify import CheckOutcome


def test_format_check_passes_valid_english_report() -> None:
    text = "# Overview\nSales grew steadily this quarter.\n# Next Steps\nExpand team."
    spec = FormatSpec(
        min_words=5,
        max_words=50,
        exact_sections=2,
        required_headings=["Overview", "Next Steps"],
        expected_language="en",
    )
    violations, result = check_format(text, spec)
    assert violations == []
    assert result.outcome == CheckOutcome.pass_


def test_format_check_detects_violations_and_thai_language() -> None:
    thai_text = "# สรุปผล\nยอดขายเติบโตต่อเนื่องในไตรมาสนี้"
    assert detect_language(thai_text) == "th"

    spec = FormatSpec(
        min_words=100,
        exact_sections=3,
        required_headings=["สรุปผล", "ข้อเสนอแนะ"],
        expected_language="en",
    )
    violations, result = check_format(thai_text, spec)
    assert result.outcome == CheckOutcome.fail
    constraints = {v.constraint for v in violations}
    assert constraints == {
        "min_words",
        "exact_sections",
        "required_heading",
        "expected_language",
    }
