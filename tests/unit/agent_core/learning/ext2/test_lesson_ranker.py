"""Unit tests for lesson_ranker verifying unhelpful lessons are demoted."""

from __future__ import annotations

from packages.agent_core.learning.ext2.lesson_ranker import rank_lessons, score_lesson
from packages.agent_core.learning.ext2.reflection_store import ReflectionLesson


def test_unhelpful_lesson_is_demoted_below_helpful_lesson() -> None:
    good = ReflectionLesson(
        lesson_id="l_good",
        owner_id="u1",
        task_type="reporting",
        text="Always check timezone before aggregating daily totals",
        helpful_count=4,
        unhelpful_count=0,
    )
    bad = ReflectionLesson(
        lesson_id="l_bad",
        owner_id="u1",
        task_type="reporting",
        text="Ignore missing rows",
        helpful_count=0,
        unhelpful_count=5,
    )
    ranked = rank_lessons([bad, good], target_task_type="reporting", limit=2)
    assert [item.lesson_id for item in ranked] == ["l_good", "l_bad"]
    assert score_lesson(good, target_task_type="reporting") > score_lesson(
        bad, target_task_type="reporting"
    )
