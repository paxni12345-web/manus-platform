"""Retention-aware transcript store supporting export and hard deletion."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from packages.contracts.realtime import TranscriptSegment


@dataclass(frozen=True, slots=True)
class RetentionPolicy:
    """Transcript retention window in days."""

    retention_days: int = 30

    def __post_init__(self) -> None:
        if self.retention_days < 0:
            raise ValueError("retention_days must be non-negative")


class TranscriptStore:
    """In-memory transcript store with retention purge, export, and hard delete."""

    def __init__(self, policy: RetentionPolicy | None = None) -> None:
        self.policy = policy or RetentionPolicy()
        self._segments: dict[str, list[TranscriptSegment]] = {}

    def add_segment(self, segment: TranscriptSegment) -> None:
        """Append a TranscriptSegment for its session."""
        self._segments.setdefault(segment.session_id, []).append(segment)

    def get_segments(self, session_id: str) -> list[TranscriptSegment]:
        """Return all stored segments for session_id ordered by start_ms."""
        return sorted(
            self._segments.get(session_id, []), key=lambda s: (s.start_ms, s.end_ms)
        )

    def delete_session(self, session_id: str) -> int:
        """Hard-delete all transcript segments for session_id; returns removed count."""
        removed = self._segments.pop(session_id, [])
        return len(removed)

    def export_markdown(self, session_id: str) -> str:
        """Export session transcript as formatted Markdown."""
        lines = [
            f"[{seg.start_ms}ms - {seg.end_ms}ms] **{seg.speaker}**: {seg.text}"
            for seg in self.get_segments(session_id)
        ]
        return "\n".join(lines)

    def export_json(self, session_id: str) -> str:
        """Export session transcript as a JSON array."""
        payload = [seg.model_dump(mode="json") for seg in self.get_segments(session_id)]
        return json.dumps(payload, ensure_ascii=False)

    def purge_expired(self, now: datetime | None = None) -> int:
        """Delete segments older than retention_days; returns number of purged items."""
        ref = now or datetime.now(UTC)
        cutoff = ref - timedelta(days=self.policy.retention_days)
        purged = 0
        for sid in list(self._segments.keys()):
            kept: list[TranscriptSegment] = []
            for seg in self._segments[sid]:
                if seg.created_at < cutoff:
                    purged += 1
                else:
                    kept.append(seg)
            if kept:
                self._segments[sid] = kept
            else:
                self._segments.pop(sid, None)
        return purged
