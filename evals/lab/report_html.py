"""Offline self-contained HTML eval lab report (tables, inline SVG chart, failures).

Callers: scripts/run_eval_matrix.py, CI artifacts, unit tests.
Constraints: Zero external CDN/CSS/JS; opens offline directly in any browser.
"""

from __future__ import annotations

import html
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, Field

from evals.lab.cost_quality_frontier import FrontierPoint

_CSS = (
    "body{font-family:system-ui,sans-serif;margin:2rem;color:#111827;background:#f9fafb}"
    "h1,h2{margin:.25rem 0 1rem}"
    ".cards{display:flex;gap:1rem;flex-wrap:wrap;margin-bottom:1.5rem}"
    ".card{background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:1rem;"
    "min-width:140px}"
    "table{width:100%;border-collapse:collapse;background:#fff;margin-bottom:1.5rem}"
    "th,td{border:1px solid #e5e7eb;padding:.5rem .75rem;text-align:left;"
    "font-size:.9rem}"
    "th{background:#f3f4f6}.ok{color:#15803d;font-weight:600}"
    ".bad{color:#b91c1c;font-weight:600}"
)


class FailedExample(BaseModel):
    """Single failing eval task snippet included in the HTML report."""

    task_id: str
    model: str
    error: str
    score: float = 0.0


class LabReportInput(BaseModel):
    """Structured input rendered into a standalone offline HTML report."""

    title: str = "Manus Eval Lab Report"
    suite: str = "all"
    total_runs: int = 0
    pass_rate: float = 0.0
    total_cost_usd: float = 0.0
    frontier: list[FrontierPoint] = Field(default_factory=list)
    failures: list[FailedExample] = Field(default_factory=list)


def _svg_bar_chart(points: Sequence[FrontierPoint]) -> str:
    if not points:
        return "<svg width='420' height='60'><text x='10' y='30'>No data</text></svg>"
    bar_h = 24
    gap = 8
    height = max(60, len(points) * (bar_h + gap) + 20)
    bars: list[str] = []
    for idx, pt in enumerate(points):
        y = 10 + idx * (bar_h + gap)
        width = max(4, int(pt.quality_score * 240))
        fill = "#9ca3af" if pt.dominated else "#2563eb"
        lbl = html.escape(f"{pt.label} ({pt.quality_score:.2f})")
        bars.append(
            f"<rect x='150' y='{y}' width='{width}' height='{bar_h}' fill='{fill}'/>"
            f"<text x='8' y='{y + 16}' font-size='12' fill='#111'>{lbl}</text>"
        )
    return f"<svg width='420' height='{height}'>{''.join(bars)}</svg>"


def render_lab_html_report(data: LabReportInput) -> str:
    """Render `LabReportInput` as a self-contained offline HTML document."""
    frontier_rows = "\n".join(
        "<tr>"
        f"<td>{html.escape(p.label)}</td>"
        f"<td>{html.escape(p.model)}</td>"
        f"<td>${p.cost_usd:.4f}</td>"
        f"<td>{p.quality_score:.3f}</td>"
        f"<td class='{'bad' if p.dominated else 'ok'}'>"
        f"{'Dominated' if p.dominated else 'Frontier'}</td>"
        "</tr>"
        for p in data.frontier
    )
    failure_rows = "\n".join(
        "<tr>"
        f"<td>{html.escape(f.task_id)}</td>"
        f"<td>{html.escape(f.model)}</td>"
        f"<td>{f.score:.2f}</td>"
        f"<td>{html.escape(f.error)}</td>"
        "</tr>"
        for f in data.failures
    )
    chart = _svg_bar_chart(data.frontier)
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>{html.escape(data.title)}</title>"
        f"<style>{_CSS}</style></head><body>"
        f"<h1>{html.escape(data.title)}</h1>"
        "<div class='cards'>"
        f"<div class='card'><strong>Suite</strong>"
        f"<div>{html.escape(data.suite)}</div></div>"
        f"<div class='card'><strong>Runs</strong><div>{data.total_runs}</div></div>"
        f"<div class='card'><strong>Pass Rate</strong>"
        f"<div>{data.pass_rate:.1%}</div></div>"
        f"<div class='card'><strong>Total Cost</strong>"
        f"<div>${data.total_cost_usd:.4f}</div></div>"
        "</div>"
        "<h2>Quality Chart</h2>"
        f"{chart}"
        "<h2>Cost-Quality Frontier</h2>"
        "<table><thead><tr><th>Config</th><th>Model</th><th>Cost</th>"
        "<th>Quality</th><th>Status</th></tr></thead>"
        f"<tbody>{frontier_rows}</tbody></table>"
        "<h2>Failed Examples</h2>"
        "<table><thead><tr><th>Task</th><th>Model</th><th>Score</th>"
        "<th>Error</th></tr></thead>"
        f"<tbody>{failure_rows}</tbody></table>"
        "</body></html>\n"
    )


def write_lab_html_report(data: LabReportInput, out_path: Path) -> Path:
    """Write standalone offline HTML report to `out_path`."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_lab_html_report(data), encoding="utf-8")
    return out_path


__all__ = [
    "FailedExample",
    "LabReportInput",
    "render_lab_html_report",
    "write_lab_html_report",
]
