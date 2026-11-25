"""Unit tests for ReflectionStore verifying PII scrubbing."""

from __future__ import annotations

from packages.agent_core.learning.ext2.privacy_scrub import contains_pii
from packages.agent_core.learning.ext2.reflection_store import ReflectionStore


def test_reflection_store_scrubs_pii_before_storage() -> None:
    store = ReflectionStore()
    lesson = store.add_lesson(
        owner_id="user_1",
        task_type="calendar",
        text="Check timezone before emailing alice@example.com or calling 081-234-5678",
        source_task_id="task_9",
    )
    assert "alice@example.com" not in lesson.text
    assert "081-234-5678" not in lesson.text
    assert not contains_pii(lesson.text)
    assert len(store.list_lessons(owner_id="user_1", task_type="calendar")) == 1
