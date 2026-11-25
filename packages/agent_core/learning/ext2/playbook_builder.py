"""Per-user and per-team playbook builder with edit and delete support.

Callers: learning_worker, API learning router, conflict_resolver.
Constraints: Scrubs PII on save; user can edit or delete entries; <= 300 LOC.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from packages.agent_core.learning.ext2.privacy_scrub import scrub_dict, scrub_text
from packages.contracts.common import UtcDateTime, new_ulid, utc_now


class PlaybookEntry(BaseModel):
    """Structured preferences, formats, and terminology for a user or team."""

    model_config = ConfigDict(extra="forbid")

    playbook_id: str = Field(default_factory=new_ulid)
    owner_id: str = Field(min_length=2, max_length=64)
    scope: str = Field(default="user", pattern="^(user|team|global)$")
    title: str = Field(min_length=2, max_length=160)
    preferred_formats: list[str] = Field(default_factory=list)
    glossary: dict[str, str] = Field(default_factory=dict)
    guidelines: list[str] = Field(default_factory=list)
    updated_at: UtcDateTime = Field(default_factory=utc_now)


class PlaybookStore:
    """In-memory repository for user/team playbooks supporting edit & delete."""

    def __init__(self) -> None:
        self._items: dict[str, PlaybookEntry] = {}

    def build_or_update(
        self,
        *,
        owner_id: str,
        title: str,
        scope: str = "user",
        preferred_formats: list[str] | None = None,
        glossary: dict[str, str] | None = None,
        guidelines: list[str] | None = None,
        playbook_id: str | None = None,
    ) -> PlaybookEntry:
        """Create or update a playbook with PII scrubbed."""
        clean_title = scrub_text(title)[:160] or "Playbook"
        clean_formats = [scrub_text(f) for f in (preferred_formats or [])]
        clean_glossary = {
            str(k): str(v) for k, v in scrub_dict(dict(glossary or {})).items()
        }
        clean_guidelines = [scrub_text(g) for g in (guidelines or [])]

        if playbook_id and playbook_id in self._items:
            existing = self._items[playbook_id]
            if existing.owner_id != owner_id:
                raise PermissionError("Cannot edit another owner's playbook")
            updated = existing.model_copy(
                update={
                    "title": clean_title,
                    "preferred_formats": clean_formats,
                    "glossary": clean_glossary,
                    "guidelines": clean_guidelines,
                    "updated_at": utc_now(),
                }
            )
            self._items[playbook_id] = updated
            return updated

        entry = PlaybookEntry(
            owner_id=owner_id,
            scope=scope,
            title=clean_title,
            preferred_formats=clean_formats,
            glossary=clean_glossary,
            guidelines=clean_guidelines,
        )
        self._items[entry.playbook_id] = entry
        return entry

    def get(self, playbook_id: str) -> PlaybookEntry | None:
        return self._items.get(playbook_id)

    def list_for_owner(self, owner_id: str) -> list[PlaybookEntry]:
        return [p for p in self._items.values() if p.owner_id == owner_id]

    def delete(self, playbook_id: str, *, owner_id: str) -> bool:
        existing = self._items.get(playbook_id)
        if existing is None or existing.owner_id != owner_id:
            return False
        del self._items[playbook_id]
        return True


__all__ = ["PlaybookEntry", "PlaybookStore"]
