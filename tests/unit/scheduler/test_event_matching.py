"""Unit tests for safe non-eval event matching DSL."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.scheduler.event_matching import matches_filter


def test_matches_filter_evaluates_dsl_and_rejects_unsafe_paths() -> None:
    payload = {"event": "push", "repo": {"name": "manus"}, "count": 5}
    dsl = {
        "and": [
            {"field": "event", "op": "eq", "value": "push"},
            {"field": "repo.name", "op": "contains", "value": "man"},
            {"field": "count", "op": "gt", "value": 2},
        ]
    }
    assert matches_filter(dsl, payload) is True
    assert (
        matches_filter({"not": {"field": "event", "op": "eq", "value": "pr"}}, payload)
        is True
    )

    with pytest.raises(AppError) as exc_op:
        matches_filter({"field": "event", "op": "eval", "value": "1"}, payload)
    assert exc_op.value.code == ErrorCode.VALIDATION_ERROR

    with pytest.raises(AppError) as exc_dunder:
        matches_filter({"field": "__class__", "op": "eq", "value": "x"}, payload)
    assert exc_dunder.value.code == ErrorCode.VALIDATION_ERROR
