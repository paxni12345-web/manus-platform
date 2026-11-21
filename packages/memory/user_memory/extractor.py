"""Extract only explicit user-stated facts and preferences (never AI inferences).

Callers: MemoryService and unit tests.
Constraints: Ignores assistant/system turns; extracts explicit user statements.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final, Literal

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.memory import MemoryItem, MemoryKind, MemoryScope

_PREF_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(?:i\s+prefer|please\s+always|my\s+preferred|ชอบ|ต้องการให้|ใช้ภาษา)\b",
    re.IGNORECASE,
)
_FACT_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(?:my\s+name\s+is|i\s+work\s+at|i\s+live\s+in|our\s+company\s+is|"
    r"ฉันชื่อ|ผมชื่อ|บริษัทของเรา)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class ConversationTurn:
    """Single conversation turn evaluated for user-stated memory extraction."""

    role: Literal["user", "assistant", "system"]
    text: str


def extract_user_stated_facts(
    turns: list[ConversationTurn],
    *,
    scope: MemoryScope = MemoryScope.user,
    source: str = "chat",
) -> list[MemoryItem]:
    """Extract MemoryItems solely from explicit user turns (never assistant turns)."""
    extracted: list[MemoryItem] = []
    now = utc_now()
    for turn in turns:
        if turn.role != "user":
            continue
        cleaned = turn.text.strip()
        if not cleaned:
            continue
        if _PREF_RE.search(cleaned):
            kind = MemoryKind.preference
        elif _FACT_RE.search(cleaned):
            kind = MemoryKind.fact
        else:
            continue
        extracted.append(
            MemoryItem(
                id=new_ulid(),
                scope=scope,
                kind=kind,
                text=cleaned,
                source=source,
                created_at=now,
            )
        )
    return extracted


__all__ = ["ConversationTurn", "extract_user_stated_facts"]
