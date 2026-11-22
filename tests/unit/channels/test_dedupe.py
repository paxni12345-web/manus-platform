"""Unit tests for EventDeduplicator."""

from __future__ import annotations

import pytest

from packages.channels.dedupe import EventDeduplicator
from packages.contracts.channels import ChannelKind


@pytest.mark.asyncio
async def test_dedupe_allows_first_and_blocks_three_repeats() -> None:
    dedupe = EventDeduplicator(ttl_seconds=60)
    results = [
        await dedupe.mark_if_new(
            ChannelKind.line_oa, "evt_dup", signature="sig", now_ts=100.0
        )
        for _ in range(3)
    ]
    assert results == [True, False, False]

    # After TTL expires, event can be accepted again
    assert (
        await dedupe.mark_if_new(
            ChannelKind.line_oa, "evt_dup", signature="sig", now_ts=200.0
        )
        is True
    )
