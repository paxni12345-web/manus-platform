"""Unit tests for spec_engine.fixture_runner scaling and respx playback."""

from __future__ import annotations

import json
import time
from pathlib import Path

from packages.connectors.spec_engine.fixture_runner import run_recorded_fixtures
from packages.connectors.spec_engine.schema import parse_spec_yaml


async def test_fixture_runner_executes_200_cases_fast(tmp_path: Path) -> None:
    raw = """
spec_version: "1.0"
id: fast_api
name: Fast API
base_url: https://api.example.com
auth:
  type: api_key
tools:
  - name: get_item
    description: Get item
    method: GET
    path: /items/{id}
"""
    spec = parse_spec_yaml(raw)
    cases = [
        {
            "name": f"case_{i}",
            "tool": "get_item",
            "args": {"id": str(i)},
            "http_mocks": [
                {
                    "method": "GET",
                    "url": f"https://api.example.com/items/{i}",
                    "status_code": 200,
                    "json": {"id": i, "ok": True},
                }
            ],
            "expect": {"contains": f'"id": {i}'},
        }
        for i in range(200)
    ]
    recorded = tmp_path / "recorded.json"
    recorded.write_text(json.dumps({"cases": cases}), encoding="utf-8")

    start = time.monotonic()
    result = await run_recorded_fixtures(spec, recorded)
    elapsed = time.monotonic() - start
    assert result.ok
    assert result.total == 200
    assert result.passed == 200
    assert elapsed < 30.0
