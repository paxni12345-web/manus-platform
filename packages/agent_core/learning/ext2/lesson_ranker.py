"""Lesson ranker for selecting high-signal lessons into prompt context.

Callers: agent_core prompt assembly, learning_worker.
Constraints: Demotes unhelpful lessons; deterministic scoring; <= 300 LOC.
"""

from __future__ import annotations

from packages.agent_core.learning.ext2.reflection_store import ReflectionLesson


def score_lesson(lesson: ReflectionLesson, *, target_task_type: str) -> float:
    """Compute ranking score from task-type match and helpful/unhelpful feedback."""
    relevance = 1.0 if lesson.task_type == target_task_type.lower() else 0.25
    total = lesson.helpful_count + lesson.unhelpful_count
    if total == 0:
        utility = 0.5
    else:
        utility = (lesson.helpful_count + 1.0) / (total + 2.0)
    penalty = 0.15 * lesson.unhelpful_count
    return round(relevance * utility - penalty, 6)


def rank_lessons(
    lessons: list[ReflectionLesson],
    *,
    target_task_type: str,
    limit: int = 5,
) -> list[ReflectionLesson]:
    """Return top `limit` lessons ordered by descending score."""
    if limit <= 0:
        return []
    ranked = sorted(
        lessons,
        key=lambda item: (
            -score_lesson(item, target_task_type=target_task_type),
            item.lesson_id,
        ),
    )
    return ranked[:limit]


__all__ = ["rank_lessons", "score_lesson"]
