"""Unit tests for spec_engine.spec_lint."""

from __future__ import annotations

from pathlib import Path

from packages.connectors.spec_engine.schema import parse_spec_yaml
from packages.connectors.spec_engine.spec_lint import lint_spec


def test_lint_warns_excess_scopes_and_fails_missing_fixtures(tmp_path: Path) -> None:
    raw = """
spec_version: "1.0"
id: demo
name: Demo
base_url: https://api.example.com
auth:
  type: oauth2
  scopes: [read, admin:all]
tools:
  - name: list_items
    description: List
    method: GET
    path: /items
    required_scopes: [read]
"""
    spec = parse_spec_yaml(raw)
    res = lint_spec(spec, connector_dir=tmp_path)
    assert not res.ok
    assert any(e.code == "MISSING_FIXTURES" for e in res.errors)
    assert any(w.code == "EXCESS_SCOPES" for w in res.warnings)


def test_lint_detects_duplicate_paths() -> None:
    raw = """
spec_version: "1.0"
id: demo
name: Demo
description: Demo connector
base_url: https://api.example.com
tools:
  - name: t1
    description: One
    method: GET
    path: /items
  - name: t2
    description: Two
    method: GET
    path: /items
"""
    spec = parse_spec_yaml(raw)
    res = lint_spec(spec)
    assert not res.ok
    assert any(e.code == "DUPLICATE_PATH" for e in res.errors)
