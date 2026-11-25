"""Unit tests for FillerGenerator."""

from __future__ import annotations

from packages.realtime.voice.filler import FillerConfig, FillerGenerator


def test_filler_disabled_returns_none() -> None:
    disabled = FillerGenerator(FillerConfig(enabled=False, delay_ms=500))
    assert disabled.next_filler(elapsed_ms=2000) is None

    enabled = FillerGenerator(FillerConfig(enabled=True, delay_ms=500, lang="th"))
    assert enabled.next_filler(elapsed_ms=200) is None
    phrase = enabled.next_filler(elapsed_ms=800)
    assert phrase is not None and len(phrase) > 0
