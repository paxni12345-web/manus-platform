"""Unit tests for evals/lab/trace_viewer_export.py step completeness."""

from __future__ import annotations

import json
from pathlib import Path

from evals.lab.trace_viewer_export import (
    build_trace_viewer_document,
    export_trace_viewer_json,
)


def test_exported_trace_preserves_every_step(tmp_path: Path) -> None:
    raw = [
        {"kind": "llm", "name": "plan", "cost_usd": 0.002, "input": {"q": "hi"}},
        {
            "kind": "tool",
            "name": "browser_open",
            "latency_ms": 42.5,
            "output": {"ok": True},
        },
        {"kind": "tool", "name": "submit", "status": "ok", "cost_usd": 0.001},
    ]
    doc = build_trace_viewer_document(
        run_id="run-7",
        task_id="T12",
        model="mock-a",
        raw_steps=raw,
    )
    out = export_trace_viewer_json(doc, tmp_path / "trace.json")
    loaded = json.loads(out.read_text("utf-8"))

    assert loaded["total_steps"] == 3
    assert len(loaded["steps"]) == 3
    assert [s["name"] for s in loaded["steps"]] == ["plan", "browser_open", "submit"]
    assert loaded["steps"][1]["output_data"] == {"ok": True}
