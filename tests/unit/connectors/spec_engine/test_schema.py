"""Unit tests for spec_engine.schema YAML parsing and validation."""

from __future__ import annotations

import pytest

from packages.connectors.spec_engine.schema import (
    SpecValidationError,
    parse_spec_yaml,
)


def test_parse_valid_spec_yaml() -> None:
    raw = """
spec_version: "1.0"
id: linear
name: Linear
base_url: https://api.linear.app
auth:
  type: api_key
  placement: header
tools:
  - name: list_issues
    description: List issues
    method: GET
    path: /graphql
"""
    spec = parse_spec_yaml(raw, source="linear/spec.yaml")
    assert spec.id == "linear"
    assert spec.spec_version == "1.0"
    assert len(spec.tools) == 1
    assert spec.tools[0].name == "list_issues"


def test_invalid_yaml_syntax_reports_line() -> None:
    raw = "spec_version: '1.0'\nid: [unclosed\n"
    with pytest.raises(SpecValidationError) as exc_info:
        parse_spec_yaml(raw, source="bad.yaml")
    assert exc_info.value.line is not None


def test_invalid_field_reports_field_and_line() -> None:
    raw = """
spec_version: "1.0"
id: "INVALID ID!"
name: Bad
base_url: https://api.example.com
tools: []
"""
    with pytest.raises(SpecValidationError) as exc_info:
        parse_spec_yaml(raw, source="bad_id.yaml")
    assert exc_info.value.field == "id"
    assert exc_info.value.line == 3


def test_unsupported_spec_version_rejected() -> None:
    raw = """
spec_version: "9.9"
id: demo
name: Demo
base_url: https://api.example.com
"""
    with pytest.raises(SpecValidationError):
        parse_spec_yaml(raw)
