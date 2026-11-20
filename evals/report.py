"""Eval report aggregation, threshold gating, baseline diff, Markdown, and CLI.

Callers: evals/runner.py, ops/CI CLI (`python -m evals.report`), and unit tests.
Constraints: Pure Pydantic + stdlib + GradeResult; <250 LOC; zero network calls.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from evals.grader_base import GradeResult


class TaskEvalResult(BaseModel):
    """Aggregated outcome of executing and grading one evaluation task."""

    task_id: str
    title: str = ""
    category: str = "general"
    mode: str = "mock"
    passed: bool
    score: float = Field(ge=0.0, le=1.0)
    status: str = "done"
    spent_usd: float = 0.0
    steps: int = 0
    elapsed_seconds: float = 0.0
    grader_results: list[GradeResult] = Field(default_factory=list)
    error: str | None = None


class CategoryMetrics(BaseModel):
    """Per-category pass rate and cost breakdown against configured threshold."""

    category: str
    total: int
    passed: int
    pass_rate: float
    required_threshold: float
    meets_threshold: bool
    total_cost_usd: float


class RegressionDiff(BaseModel):
    """Comparison of current eval results against a prior baseline JSON report."""

    baseline_pass_rate: float
    current_pass_rate: float
    pass_rate_delta: float
    avg_cost_delta_usd: float
    regressions: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)


class EvalRunReport(BaseModel):
    """Complete evaluation suite summary serialized to JSON and Markdown."""

    version: str = "1.0.0"
    mode: str
    generated_at: str
    total_tasks: int
    passed_tasks: int
    failed_tasks: int
    pass_rate: float
    mode_threshold: float
    total_cost_usd: float
    avg_cost_usd: float
    max_avg_cost_usd: float
    gate_passed: bool
    by_category: dict[str, CategoryMetrics] = Field(default_factory=dict)
    results: list[TaskEvalResult] = Field(default_factory=list)
    diff: RegressionDiff | None = None


def compare_baseline(
    current: EvalRunReport, baseline: Mapping[str, Any]
) -> RegressionDiff:
    """Compute pass-rate/cost deltas and regressed or improved task IDs."""
    prev = {
        str(x["task_id"]): bool(x.get("passed", False))
        for x in (baseline.get("results") or ())
        if isinstance(x, Mapping) and "task_id" in x
    }
    regs = sorted(
        r.task_id
        for r in current.results
        if prev.get(r.task_id) is True and not r.passed
    )
    imps = sorted(
        r.task_id for r in current.results if prev.get(r.task_id) is False and r.passed
    )
    b_rate = float(baseline.get("pass_rate", 0.0))
    b_cost = float(baseline.get("avg_cost_usd", 0.0))
    return RegressionDiff(
        baseline_pass_rate=round(b_rate, 4),
        current_pass_rate=current.pass_rate,
        pass_rate_delta=round(current.pass_rate - b_rate, 4),
        avg_cost_delta_usd=round(current.avg_cost_usd - b_cost, 6),
        regressions=regs,
        improvements=imps,
    )


def build_eval_report(
    results: Sequence[TaskEvalResult],
    *,
    mode: str = "mock",
    config: Mapping[str, Any] | None = None,
    baseline: Mapping[str, Any] | None = None,
) -> EvalRunReport:
    """Aggregate TaskEvalResults into an EvalRunReport with category/cost gating."""
    cfg = config or {}
    m_cfg = (cfg.get("modes") or {}).get(mode) or {}
    mt = float(m_cfg.get("min_pass_rate", 1.0 if mode != "live" else 0.85))
    max_avg = float((cfg.get("cost_guard") or {}).get("max_avg_cost_per_task_usd", 1.0))
    cat_cfg = cfg.get("category_thresholds") or {}
    items = list(results)
    total = len(items)
    passed_n = sum(1 for r in items if r.passed)
    rate = round(passed_n / total, 4) if total else 0.0
    tot_cost = round(sum(r.spent_usd for r in items), 6)
    avg_cost = round(tot_cost / total, 6) if total else 0.0
    grouped: dict[str, list[TaskEvalResult]] = {}
    for item in items:
        grouped.setdefault(item.category, []).append(item)
    by_cat: dict[str, CategoryMetrics] = {}
    for cat, cs in sorted(grouped.items()):
        cp = sum(1 for r in cs if r.passed)
        cr = round(cp / len(cs), 4)
        req = float((cat_cfg.get(cat) or {}).get(mode, mt))
        by_cat[cat] = CategoryMetrics(
            category=cat,
            total=len(cs),
            passed=cp,
            pass_rate=cr,
            required_threshold=req,
            meets_threshold=cr + 1e-9 >= req,
            total_cost_usd=round(sum(r.spent_usd for r in cs), 6),
        )
    ok = (
        total > 0
        and rate + 1e-9 >= mt
        and avg_cost <= max_avg + 1e-9
        and all(m.meets_threshold for m in by_cat.values())
    )
    report = EvalRunReport.model_validate(
        {
            "version": str(cfg.get("version", "1.0.0")),
            "mode": mode,
            "generated_at": datetime.now(UTC).isoformat(),
            "total_tasks": total,
            "passed_tasks": passed_n,
            "failed_tasks": total - passed_n,
            "pass_rate": rate,
            "mode_threshold": mt,
            "total_cost_usd": tot_cost,
            "avg_cost_usd": avg_cost,
            "max_avg_cost_usd": max_avg,
            "gate_passed": ok,
            "by_category": by_cat,
            "results": items,
        }
    )
    if baseline is not None:
        return report.model_copy(update={"diff": compare_baseline(report, baseline)})
    return report


def render_markdown_report(report: EvalRunReport) -> str:
    """Format an EvalRunReport into a concise Markdown summary table."""
    badge = "PASS" if report.gate_passed else "FAIL"
    pr, mt = f"{report.pass_rate:.1%}", f"{report.mode_threshold:.1%}"
    lines = [
        f"# Manus Eval Report ({report.mode}) — {badge}",
        f"- **Pass Rate**: {report.passed_tasks}/{report.total_tasks} ({pr}, min {mt})",
        f"- **Cost**: `${report.total_cost_usd:.4f}` total, "
        f"`${report.avg_cost_usd:.4f}` avg (cap `${report.max_avg_cost_usd:.2f}`)",
        "",
        "## Category Breakdown",
        "| Category | Passed | Rate | Threshold | Cost (USD) | Status |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for m in report.by_category.values():
        st = "PASS" if m.meets_threshold else "FAIL"
        row = f"{m.passed}/{m.total} | {m.pass_rate:.1%} | {m.required_threshold:.1%}"
        lines.append(f"| {m.category} | {row} | ${m.total_cost_usd:.4f} | {st} |")
    if (d := report.diff) is not None:
        lines.extend(
            [
                "",
                "## Baseline Comparison",
                f"- **Pass Rate Delta**: {d.pass_rate_delta:+.1%}",
                f"- **Avg Cost Delta**: ${d.avg_cost_delta_usd:+.4f}",
                f"- **Regressions**: {', '.join(d.regressions) or 'none'}",
                f"- **Improvements**: {', '.join(d.improvements) or 'none'}",
            ]
        )
    if failed := [r for r in report.results if not r.passed]:
        lines.extend(["", "## Failed Tasks"])
        for r in failed:
            why = r.error or "; ".join(
                g.notes for g in r.grader_results if not g.passed
            )
            lines.append(f"- **{r.task_id}** ({r.category}): {why}")
    return "\n".join(lines) + "\n"


def _write_text(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def write_json_report(report: EvalRunReport, path: Path) -> Path:
    """Write formatted EvalRunReport JSON to disk."""
    return _write_text(path, report.model_dump_json(indent=2) + "\n")


def write_markdown_report(report: EvalRunReport, path: Path) -> Path:
    """Render and write Markdown summary report to disk."""
    return _write_text(path, render_markdown_report(report))


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint rendering Markdown/regression diff from an eval-results JSON."""
    p = argparse.ArgumentParser(description="Render eval report Markdown and diff.")
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--markdown-out", type=Path, default=None)
    p.add_argument("--baseline", type=Path, default=None)
    a = p.parse_args(list(argv) if argv is not None else None)
    rep = EvalRunReport.model_validate_json(a.input.read_text("utf-8"))
    if a.baseline and a.baseline.is_file():
        diff = compare_baseline(rep, json.loads(a.baseline.read_text("utf-8")))
        rep = rep.model_copy(update={"diff": diff})
    if a.markdown_out:
        write_markdown_report(rep, a.markdown_out)
    else:
        print(render_markdown_report(rep))
    return 0 if rep.gate_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
