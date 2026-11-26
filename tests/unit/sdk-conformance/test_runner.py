"""Unit tests for packages/sdk-conformance/runner.py and report.py."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any


def _load_mod(name: str, rel_path: str) -> ModuleType:
    root = Path(__file__).resolve().parents[3]
    path = root / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_runner_mod = _load_mod("sdk_conformance_runner", "packages/sdk-conformance/runner.py")
_report_mod = _load_mod("sdk_conformance_report", "packages/sdk-conformance/report.py")


def test_runner_and_report_matrix() -> None:
    cases_dir = Path(__file__).resolve().parents[3] / "packages/sdk-conformance/cases"
    runner = _runner_mod.ConformanceRunner(cases_dir, api_key="sk-secret-xyz")

    def go_exec(case: dict[str, Any]) -> dict[str, Any]:
        return {"status": case["expect"]["status"], "logs": ["clean"]}

    def ruby_exec(case: dict[str, Any]) -> dict[str, Any]:
        if case["id"] == "C035":
            return {"status": 200, "logs": ["leaked sk-secret-xyz"]}
        return {"status": case["expect"]["status"], "logs": []}

    go_summary = runner.run_language("go", "0.1.0", go_exec, case_ids=["C001", "C035"])
    ruby_summary = runner.run_language(
        "ruby", "0.1.0", ruby_exec, case_ids=["C001", "C035"]
    )

    assert go_summary.passed_count == 2
    assert go_summary.failed_count == 0
    assert ruby_summary.passed_count == 1
    assert ruby_summary.failed_count == 1

    matrix = _report_mod.build_matrix([go_summary, ruby_summary])
    assert matrix["case_ids"] == ["C001", "C035"]
    md = _report_mod.render_markdown_table([go_summary, ruby_summary])
    assert "| go | 0.1.0 | 2 | 0 | 2 | 100.00% |" in md
    assert "| ruby | 0.1.0 | 1 | 1 | 2 | 50.00% |" in md
    parsed_json = json.loads(_report_mod.render_json_report([go_summary, ruby_summary]))
    assert len(parsed_json["languages"]) == 2
