"""Unit tests for QualityFilter."""

from __future__ import annotations

from packages.mlops.datasets.quality_filter import (
    QualityCandidate,
    QualityCriteria,
    QualityFilter,
)


def test_adjustable_criteria_and_rejection_report() -> None:
    flt = QualityFilter(
        QualityCriteria(
            min_length=5, allowed_languages=frozenset({"th"}), min_judge_score=0.8
        )
    )
    candidates = (
        QualityCandidate("ok", "สวัสดีครับ", "th", True, 0.9),
        QualityCandidate("short", "hi", "th", True, 0.9),
        QualityCandidate("lang", "hello world", "en", True, 0.9),
        QualityCandidate("inc", "ไม่สมบูรณ์", "th", False, 0.9),
        QualityCandidate("low", "พอใช้ได้ครับ", "th", True, 0.4),
    )
    report = flt.filter(candidates)
    assert report.kept == ("ok",)
    assert report.total_input == 5
    assert report.rejected_counts == {
        "too_short": 1,
        "unsupported_language": 1,
        "incomplete": 1,
        "low_judge_score": 1,
    }
