"""Integration test: SDK conformance runner against offline mock server & report."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_SDK_CONF_DIR = _ROOT / "packages" / "sdk-conformance"


def _load_sdk_module(module_name: str, file_name: str) -> ModuleType:
    if module_name in sys.modules:
        return sys.modules[module_name]
    path = _SDK_CONF_DIR / file_name
    spec = importlib.util.spec_from_file_location(module_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.integration
def test_sdk_conformance_runner_executes_all_cases_and_renders_reports() -> None:
    mock_mod = _load_sdk_module("sdk_conformance_mock_server", "mock_server.py")
    runner_mod = _load_sdk_module("sdk_conformance_runner", "runner.py")
    report_mod = _load_sdk_module("sdk_conformance_report", "report.py")

    cases_dir = _SDK_CONF_DIR / "cases"
    cases = mock_mod.load_cases(cases_dir)
    handler = mock_mod.ConformanceMockHandler(cases)
    runner = runner_mod.ConformanceRunner(cases_dir, api_key="sk-test-secret-12345")
    assert len(runner.cases) >= 40

    def _mock_executor(case: dict[str, Any]) -> dict[str, Any]:
        cid = str(case["id"])
        req = dict(case.get("request", {}))
        method = str(req.get("method", "GET"))
        path = str(req.get("path", "/v1/tasks"))
        headers = dict(req.get("headers", {}))
        resp = handler.handle_request(cid, method, path, headers=headers)
        retries = int(case.get("mock", {}).get("retries", 0))
        for _ in range(retries):
            if resp.status in (429, 500, 502, 503):
                resp = handler.handle_request(cid, method, path, headers=headers)
        return {
            "status": resp.status,
            "logs": [
                mock_mod.redact_secret(
                    "auth=sk-test-secret-12345", "sk-test-secret-12345"
                )
            ],
        }

    py_summary = runner.run_language("python", "1.0.0", _mock_executor)
    handler.reset()
    ts_summary = runner.run_language("typescript", "1.0.0", _mock_executor)

    assert py_summary.passed_count == len(runner.cases)
    assert py_summary.failed_count == 0
    assert ts_summary.passed_count == len(runner.cases)
    assert ts_summary.failed_count == 0

    md_table = report_mod.render_markdown_table([py_summary, ts_summary])
    assert "| python | 1.0.0 |" in md_table
    assert "| typescript | 1.0.0 |" in md_table

    parsed = json.loads(report_mod.render_json_report([py_summary, ts_summary]))
    assert len(parsed["languages"]) == 2
    assert parsed["languages"][0]["pass_rate"] == 100.0
