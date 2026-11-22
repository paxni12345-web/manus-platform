"""Export eval execution traces for the admin trace viewer.

Callers: Admin trace UI exporter, evals/lab/report_html.py, unit tests.
Constraints: Preserves every step in order; pure Pydantic + stdlib JSON.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class TraceStepView(BaseModel):
    """Normalized single step rendered by the admin trace viewer."""

    step_index: int
    kind: str
    name: str
    status: str = "ok"
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    input_data: dict[str, Any] = Field(default_factory=dict)
    output_data: dict[str, Any] = Field(default_factory=dict)


class TraceViewerDocument(BaseModel):
    """Complete admin-viewer trace payload for one eval run."""

    run_id: str
    task_id: str
    model: str
    total_steps: int
    total_cost_usd: float
    steps: list[TraceStepView] = Field(default_factory=list)


def build_trace_viewer_document(
    *,
    run_id: str,
    task_id: str,
    model: str,
    raw_steps: Sequence[dict[str, Any]],
) -> TraceViewerDocument:
    """Convert raw step dicts into a normalized TraceViewerDocument."""
    steps: list[TraceStepView] = []
    total_cost = 0.0
    for idx, raw in enumerate(raw_steps):
        cost = float(raw.get("cost_usd", 0.0) or 0.0)
        total_cost += cost
        steps.append(
            TraceStepView(
                step_index=int(raw.get("step_index", idx)),
                kind=str(raw.get("kind", "tool")),
                name=str(raw.get("name", f"step_{idx}")),
                status=str(raw.get("status", "ok")),
                latency_ms=float(raw.get("latency_ms", 0.0) or 0.0),
                cost_usd=cost,
                input_data=dict(raw.get("input", raw.get("input_data", {})) or {}),
                output_data=dict(raw.get("output", raw.get("output_data", {})) or {}),
            )
        )
    return TraceViewerDocument(
        run_id=run_id,
        task_id=task_id,
        model=model,
        total_steps=len(steps),
        total_cost_usd=round(total_cost, 6),
        steps=steps,
    )


def export_trace_viewer_json(doc: TraceViewerDocument, out_path: Path) -> Path:
    """Write `doc` to `out_path` as formatted JSON for admin viewer ingestion."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(doc.model_dump_json(indent=2), encoding="utf-8")
    return out_path


__all__ = [
    "TraceStepView",
    "TraceViewerDocument",
    "build_trace_viewer_document",
    "export_trace_viewer_json",
]
