"""Unit tests for `packages.platform.analytics.sink`."""

from __future__ import annotations

import pytest

from packages.platform.analytics.events import build_analytics_event
from packages.platform.analytics.sink import AnalyticsSink


@pytest.mark.asyncio
async def test_analytics_sink_respects_consent() -> None:
    sink = AnalyticsSink()
    ev = build_analytics_event("page_view", distinct_id="u1")

    assert await sink.track(ev, consent_analytics=False) is False
    assert sink.recorded == []

    assert await sink.track(ev, consent_analytics=True) is True
    assert len(sink.recorded) == 1
