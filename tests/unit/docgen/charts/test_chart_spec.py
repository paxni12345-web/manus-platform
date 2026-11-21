"""Unit tests for packages/docgen/charts/chart_spec.py."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.docgen.charts.chart_spec import validate_chart_spec


def test_chart_spec_validates_and_points_to_mismatched_series() -> None:
    spec = validate_chart_spec(
        {
            "type": "bar",
            "title": "Revenue",
            "labels": ["Q1", "Q2"],
            "series": [{"name": "2026", "values": [10, 20]}],
        }
    )
    assert spec.type == "bar"

    with pytest.raises(ValidationError, match=r"series\[0\]\.values"):
        validate_chart_spec(
            {
                "type": "bar",
                "title": "Bad",
                "labels": ["Q1", "Q2"],
                "series": [{"name": "2026", "values": [10]}],
            }
        )
