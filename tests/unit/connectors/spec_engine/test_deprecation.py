"""Unit tests for spec_engine.deprecation."""

from __future__ import annotations

from datetime import UTC, datetime

from packages.connectors.spec_engine.deprecation import (
    build_deprecation_notices,
    filter_active_specs,
    is_deprecated,
    is_sunset,
)
from packages.connectors.spec_engine.schema import parse_spec_yaml


def test_deprecation_and_sunset_filtering() -> None:
    active = parse_spec_yaml(
        """
spec_version: "1.0"
id: active_conn
name: Active
base_url: https://api.example.com
tools: []
"""
    )
    closed = parse_spec_yaml(
        """
spec_version: "1.0"
id: old_conn
name: Old
base_url: https://old.example.com
deprecation:
  deprecated: true
  sunset_at: "2024-06-01T00:00:00Z"
  replacement_id: active_conn
tools: []
"""
    )
    now = datetime(2026, 1, 1, tzinfo=UTC)
    assert is_deprecated(closed) is True
    assert is_sunset(closed, now=now) is True
    assert [s.id for s in filter_active_specs([active, closed], now=now)] == [
        "active_conn"
    ]

    notices = build_deprecation_notices([active, closed], {"old_conn"})
    assert len(notices) == 1
    assert notices[0].replacement_id == "active_conn"
