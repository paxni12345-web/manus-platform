"""Unit tests for packages.skills.authoring.eval_harness."""

from __future__ import annotations

from packages.skills.authoring.eval_harness import EvalTask, evaluate_skill


def test_evaluate_skill_reports_before_and_after_scores() -> None:
    tasks = [
        EvalTask("t1", "Summarize tax rules", ("vat", "7%")),
        EvalTask("t2", "Format receipt", ("tax_id", "total")),
    ]

    def fake_runner(prompt: str, skill_body: str | None) -> str:
        if skill_body is None:
            return "Generic answer without details"
        if "tax" in prompt.lower():
            return "Apply VAT at 7% rate."
        return "Include tax_id and total amount."

    report = evaluate_skill(tasks, fake_runner, "Always include VAT 7%, tax_id, total.")
    assert report.mean_baseline == 0.0
    assert report.mean_with_skill == 1.0
    assert report.mean_delta == 1.0
    assert len(report.comparisons) == 2
