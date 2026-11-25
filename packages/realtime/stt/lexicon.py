"""Custom per-user and per-org STT lexicon for brand names and domain terms."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class LexiconEntry:
    """Custom vocabulary entry with optional phonetic/misspelling aliases."""

    term: str
    boost: float = 1.5
    aliases: tuple[str, ...] = ()


@dataclass(slots=True)
class _ScopeLexicon:
    entries: dict[str, LexiconEntry] = field(default_factory=dict)


class CustomLexiconStore:
    """Stores custom STT terms per org and user and applies transcript normalization."""

    def __init__(self) -> None:
        self._org_lexicons: dict[str, _ScopeLexicon] = {}
        self._user_lexicons: dict[tuple[str, str], _ScopeLexicon] = {}

    def add_term(
        self,
        org_id: str,
        term: str,
        *,
        user_id: str | None = None,
        boost: float = 1.5,
        aliases: tuple[str, ...] = (),
    ) -> None:
        """Register a custom term for an org or specific user within an org."""
        cleaned = term.strip()
        if not cleaned:
            raise ValueError("Lexicon term must be non-empty")
        entry = LexiconEntry(term=cleaned, boost=boost, aliases=aliases)
        if user_id is None:
            scope = self._org_lexicons.setdefault(org_id, _ScopeLexicon())
        else:
            scope = self._user_lexicons.setdefault((org_id, user_id), _ScopeLexicon())
        scope.entries[cleaned] = entry

    def get_entries(
        self, org_id: str, user_id: str | None = None
    ) -> list[LexiconEntry]:
        """Return combined org and user lexicon entries."""
        merged: dict[str, LexiconEntry] = {}
        org_scope = self._org_lexicons.get(org_id)
        if org_scope:
            merged.update(org_scope.entries)
        if user_id is not None:
            user_scope = self._user_lexicons.get((org_id, user_id))
            if user_scope:
                merged.update(user_scope.entries)
        return list(merged.values())

    def get_terms(self, org_id: str, user_id: str | None = None) -> tuple[str, ...]:
        """Return tuple of boosted term strings for STT provider hints."""
        return tuple(e.term for e in self.get_entries(org_id, user_id))

    def apply_postprocess(
        self, text: str, org_id: str, user_id: str | None = None
    ) -> str:
        """Replace known aliases with canonical lexicon terms."""
        out = text
        for entry in self.get_entries(org_id, user_id):
            for alias in entry.aliases:
                if alias and alias in out:
                    out = out.replace(alias, entry.term)
        return out
