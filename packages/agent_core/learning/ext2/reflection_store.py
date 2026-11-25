"""Short-lesson reflection store grouped by task type.

Callers: lesson_ranker, learning_worker, forget.
Constraints: Never stores raw PII; supports deletion by source task_id; <= 300 LOC.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from packages.agent_core.learning.ext2.privacy_scrub import contains_pii, scrub_text
from packages.contracts.common import UtcDateTime, new_ulid, utc_now


class ReflectionLesson(BaseModel):
    """Short actionable lesson learned for a specific task category."""

    model_config = ConfigDict(extra="forbid")

    lesson_id: str = Field(default_factory=new_ulid)
    owner_id: str = Field(min_length=2, max_length=64)
    task_type: str = Field(min_length=1, max_length=64)
    text: str = Field(min_length=4, max_length=400)
    scope: str = Field(default="user", pattern="^(user|team|global)$")
    source_task_id: str | None = Field(default=None, max_length=64)
    helpful_count: int = Field(default=0, ge=0)
    unhelpful_count: int = Field(default=0, ge=0)
    created_at: UtcDateTime = Field(default_factory=utc_now)


class ReflectionStore:
    """In-memory store for PII-scrubbed short reflection lessons."""

    def __init__(self) -> None:
        self._lessons: dict[str, ReflectionLesson] = {}

    def add_lesson(
        self,
        *,
        owner_id: str,
        task_type: str,
        text: str,
        scope: str = "user",
        source_task_id: str | None = None,
    ) -> ReflectionLesson:
        """Scrub and persist a short lesson; raises if still contains PII."""
        cleaned = scrub_text(text).strip()[:400]
        if contains_pii(cleaned):
            raise ValueError("Lesson still contains unredacted PII")
        lesson = ReflectionLesson(
            owner_id=owner_id,
            task_type=task_type.strip().lower() or "general",
            text=cleaned,
            scope=scope,
            source_task_id=source_task_id,
        )
        self._lessons[lesson.lesson_id] = lesson
        return lesson

    def list_lessons(
        self, *, owner_id: str, task_type: str | None = None
    ) -> list[ReflectionLesson]:
        return [
            item
            for item in self._lessons.values()
            if item.owner_id == owner_id
            and (task_type is None or item.task_type == task_type.lower())
        ]

    def record_outcome(
        self, lesson_id: str, *, helpful: bool
    ) -> ReflectionLesson | None:
        item = self._lessons.get(lesson_id)
        if item is None:
            return None
        updated = item.model_copy(
            update={
                "helpful_count": item.helpful_count + (1 if helpful else 0),
                "unhelpful_count": item.unhelpful_count + (0 if helpful else 1),
            }
        )
        self._lessons[lesson_id] = updated
        return updated

    def delete_by_source_task(self, task_id: str) -> int:
        to_delete = [
            lid for lid, item in self._lessons.items() if item.source_task_id == task_id
        ]
        for lid in to_delete:
            del self._lessons[lid]
        return len(to_delete)


__all__ = ["ReflectionLesson", "ReflectionStore"]
