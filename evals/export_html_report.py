"""Export an EvalRunReport as a self-contained offline single-file HTML report.

Callers: CI pipelines, developer CLI, unit tests.
Constraints: Pure Python + stdlib; zero external CDN/CSS/JS; <130 LOC.
"""

from __future__ import annotations

import html
from pathlib import Path

from evals.report import EvalRunReport

_CSS = (
    "body{font-family:system-ui,sans-serif;margin:2rem;color:#111;background:#fafafa}"
    ".cards{display:flex;gap:1rem;margin-bottom:1.5rem;flex-wrap:wrap}"
    ".card{background:#fff;border:1px solid #ddd;border-radius:8px;"
    "padding:1rem;min-width:140px}"
    "table{width:100%;border-collapse:collapse;background:#fff;margin-top:1rem}"
    "th,td{border:1px solid #e2e2e2;padding:.5rem .75rem;text-align:left;"
    "font-size:.9rem}"
    "th{background:#f3f4f6}.pass{color:#15803d;font-weight:600}"
    ".fail{color:#b91c1c;font-weight:600}"
)


def render_html_report(report: EvalRunReport) -> str:
    """Render an EvalRunReport into a standalone offline HTML document."""
    gate_cls = "pass" if report.gate_passed else "fail"
    gate_lbl = "PASS" if report.gate_passed else "FAIL"
    rows: list[str] = []
    for r in report.results:
        cls = "pass" if r.passed else "fail"
        lbl = "PASS" if r.passed else "FAIL"
        err = html.escape(r.error or "")
        rows.append(
            f"<tr><td>{html.escape(r.task_id)}</td>"
            f"<td>{html.escape(r.title)}</td>"
            f"<td>{html.escape(r.category)}</td>"
            f"<td class='{cls}'>{lbl}</td>"
            f"<td>{r.score:.2f}</td>"
            f"<td>${r.spent_usd:.4f}</td>"
            f"<td>{r.elapsed_seconds:.2f}s</td>"
            f"<td>{err}</td></tr>"
        )
    table_body = "\n".join(rows)
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>Manus Eval Report ({html.escape(report.mode)})</title>"
        f"<style>{_CSS}</style></head><body>"
        f"<h1>Manus Eval Report — <span class='{gate_cls}'>{gate_lbl}</span></h1>"
        "<div class='cards'>"
        f"<div class='card'><strong>Mode</strong>"
        f"<div>{html.escape(report.mode)}</div></div>"
        f"<div class='card'><strong>Passed</strong>"
        f"<div>{report.passed_tasks}/{report.total_tasks}</div></div>"
        f"<div class='card'><strong>Pass Rate</strong>"
        f"<div>{report.pass_rate:.1%}</div></div>"
        f"<div class='card'><strong>Avg Cost</strong>"
        f"<div>${report.avg_cost_usd:.4f}</div></div>"
        "</div>"
        "<table><thead><tr><th>ID</th><th>Title</th><th>Category</th><th>Status</th>"
        "<th>Score</th><th>Cost</th><th>Time</th><th>Error</th></tr></thead>"
        f"<tbody>{table_body}</tbody></table></body></html>\n"
    )


def export_html_report(report: EvalRunReport, out_path: Path) -> Path:
    """Write the standalone HTML report to `out_path` and return it."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_html_report(report), encoding="utf-8")
    return out_path
