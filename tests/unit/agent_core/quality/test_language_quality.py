"""Unit tests for packages/agent_core/quality/language_quality.py."""

from __future__ import annotations

from packages.agent_core.quality.language_quality import check_language_quality


def test_language_quality_flags_english_reply_for_thai_target() -> None:
    bad = check_language_quality(
        "Here is your quarterly sales report.", target_lang="th"
    )
    assert bad.ok is False
    assert bad.detected_lang == "en"

    good = check_language_quality("นี่คือรายงานสรุปยอดขายประจำไตรมาสครับ", target_lang="th")
    assert good.ok is True
    assert good.detected_lang == "th"
