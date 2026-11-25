"""Regression failure-taxonomy test for `FM18_formatting_drift`."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from packages.agent_core.learning.ext2.failure_taxonomy import classify_failure

_FIXTURE_DIR = (
    Path(__file__).resolve().parents[4]
    / "fixtures"
    / "failure_modes"
    / "FM18_formatting_drift"
)


def test_failure_fm18_formatting_drift() -> None:
    """Classifier matches expected category for fixture."""
    trace = json.loads((_FIXTURE_DIR / "trace.json").read_text(encoding="utf-8"))
    expected = yaml.safe_load(
        (_FIXTURE_DIR / "expected.yaml").read_text(encoding="utf-8")
    )
    rec = classify_failure(trace)
    assert rec.category.value == expected["expected_category"]
    assert rec.confidence >= float(expected["min_confidence"])
