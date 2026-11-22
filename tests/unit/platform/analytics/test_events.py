"""Unit tests for `packages.platform.analytics.events`."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.platform.analytics.events import build_analytics_event


def test_analytics_event_rejects_pii_fields() -> None:
    ev = build_analytics_event(
        "task_completed", distinct_id="usr_anon", properties={"mode": "fast"}
    )
    assert ev.properties["mode"] == "fast"

    with pytest.raises(ValidationError):
        build_analytics_event(
            "task_completed",
            distinct_id="usr_anon",
            properties={"email": "bob@example.com"},
        )
