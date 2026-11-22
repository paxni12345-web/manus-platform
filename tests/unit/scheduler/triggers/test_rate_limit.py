"""Unit tests for TriggerRateLimiter flood protection."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.scheduler.triggers.rate_limit import TriggerRateLimiter


def test_trigger_rate_limiter_blocks_flood_and_recovers() -> None:
    limiter = TriggerRateLimiter(max_events=2, window_seconds=10.0)
    limiter.check_and_record(owner_id="u1", trigger_id="t1", now=100.0)
    limiter.check_and_record(owner_id="u1", trigger_id="t1", now=101.0)

    with pytest.raises(AppError) as exc_info:
        limiter.check_and_record(owner_id="u1", trigger_id="t1", now=102.0)
    assert exc_info.value.code == ErrorCode.RATE_LIMITED

    limiter.check_and_record(owner_id="u1", trigger_id="t1", now=111.0)
