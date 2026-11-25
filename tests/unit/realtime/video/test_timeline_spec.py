"""Unit tests for TimelineSpec validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.realtime.video.timeline_spec import TimelineClip, TimelineSpec


def test_invalid_timeline_spec_fails_before_render() -> None:
    with pytest.raises(ValidationError):
        TimelineSpec(clips=[])

    with pytest.raises(ValidationError):
        TimelineClip(source_path="clip.mp4", start_ms=5000, end_ms=1000)

    valid = TimelineSpec(
        clips=[TimelineClip(source_path="clip.mp4", start_ms=0, end_ms=2000)]
    )
    assert valid.fps == 30
