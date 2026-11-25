"""Bilingual Thai/English meeting summarizer extracting action items and due dates."""

from __future__ import annotations

import re
from dataclasses import dataclass

from packages.contracts.realtime import MeetingRecord, TranscriptSegment


@dataclass(frozen=True, slots=True)
class ActionItem:
    """Structured action item extracted from a meeting transcript."""

    description: str
    owner: str
    due_date: str | None = None


@dataclass(frozen=True, slots=True)
class MeetingSummary:
    """Structured Markdown summary and extracted action items."""

    markdown: str
    action_items: list[ActionItem]


_DUE_PATTERN = re.compile(
    r"(?:by|due|ภายใน|ส่งวัน)\s+([A-Za-z0-9ก-๙/\-]+)", re.IGNORECASE
)
_ACTION_MARKERS = ("action:", "todo:", "มอบหมาย", "ฝาก", "ต้องทำ", "follow up")


class MeetingSummarizer:
    """Extracts Thai/English action items with owners and due dates from transcripts."""

    def summarize(
        self,
        segments: list[TranscriptSegment],
        record: MeetingRecord | None = None,
    ) -> MeetingSummary:
        """Produce a Markdown summary and list of ActionItems."""
        action_items: list[ActionItem] = []
        notes: list[str] = []

        for seg in segments:
            text = seg.text.strip()
            if not text:
                continue
            notes.append(f"- **{seg.speaker}**: {text}")
            lowered = text.lower()
            if any(marker in lowered for marker in _ACTION_MARKERS):
                due_match = _DUE_PATTERN.search(text)
                due_date = due_match.group(1) if due_match else None
                action_items.append(
                    ActionItem(
                        description=text,
                        owner=seg.speaker,
                        due_date=due_date,
                    )
                )

        lines = [
            "## Meeting Summary",
            "",
            "### Discussion",
            *notes,
            "",
            "### Action Items",
        ]
        for item in action_items:
            due_str = f" (Due: {item.due_date})" if item.due_date else ""
            lines.append(f"- [{item.owner}] {item.description}{due_str}")

        markdown = "\n".join(lines)
        if record is not None:
            record.summary_markdown = markdown
            record.action_items = [
                f"{it.owner}: {it.description}" for it in action_items
            ]
        return MeetingSummary(markdown=markdown, action_items=action_items)
