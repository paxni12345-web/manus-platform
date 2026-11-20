"""Structured markdown notes and findings manager inside workspace.

Reads and writes `notes.md` (with idempotent `## section` updates) and
`findings/*.md`, fetching relevant entries into prompt context.
"""

from __future__ import annotations

import os
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from packages.context.relevance import MemoryItem, rank_relevant
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.files import validate_workspace_relative_path

_SECTION_RE = re.compile(r"^##\s+(.+?)\s*$")
_SLUG_INVALID_RE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True, slots=True)
class NoteEntry:
    """Structured note section or finding document."""

    key: str
    title: str
    content: str
    path: str
    updated_at: datetime


def _normalize_slug(slug: str) -> str:
    """Sanitize a finding identifier to a safe `.md` filename."""
    cleaned = slug.strip().removesuffix(".md")
    cleaned = _SLUG_INVALID_RE.sub("-", cleaned).strip("-.")
    if not cleaned:
        raise AppError(ErrorCode.VALIDATION_ERROR, "Finding slug cannot be empty.")
    return f"{cleaned}.md"


def _parse_markdown_sections(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Split markdown text into optional preamble and `(heading, body)` pairs."""
    preamble: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    heading: str | None = None
    buf: list[str] = []
    for line in text.splitlines():
        match = _SECTION_RE.match(line)
        if match is not None:
            if heading is not None:
                sections.append((heading, buf))
            heading = match.group(1).strip()
            buf = []
        elif heading is None:
            preamble.append(line)
        else:
            buf.append(line)
    if heading is not None:
        sections.append((heading, buf))
    return "\n".join(preamble).strip(), [
        (title, "\n".join(lines).strip()) for title, lines in sections
    ]


def _render_markdown_sections(
    preamble: str, sections: Sequence[tuple[str, str]]
) -> str:
    """Render preamble and sections cleanly into markdown."""
    blocks: list[str] = [preamble.strip()] if preamble.strip() else []
    for title, body in sections:
        body_clean = body.strip()
        blocks.append(f"## {title}\n\n{body_clean}" if body_clean else f"## {title}")
    return ("\n\n".join(blocks) + "\n") if blocks else ""


class NotesManager:
    """Manages workspace `notes.md` and `findings/*.md` safely."""

    def __init__(
        self,
        workspace_root: str | Path,
        *,
        notes_filename: str = "notes.md",
        findings_dir: str = "findings",
    ) -> None:
        self._root = Path(os.path.realpath(workspace_root))
        self._notes_rel = self._clean_rel(notes_filename)
        self._findings_rel = self._clean_rel(findings_dir)

    @staticmethod
    def _clean_rel(relative_path: str) -> str:
        """Validate workspace-relative path against traversal."""
        rel = relative_path.strip().removeprefix("/workspace/")
        try:
            return validate_workspace_relative_path(rel)
        except ValueError as exc:
            raise AppError(ErrorCode.PATH_TRAVERSAL, str(exc)) from exc

    def _confine(self, relative_path: str) -> Path:
        """Resolve a workspace-relative path strictly inside `self._root`."""
        clean = self._clean_rel(relative_path)
        candidate = Path(os.path.realpath(self._root / clean))
        if candidate != self._root and not candidate.is_relative_to(self._root):
            raise AppError(ErrorCode.PATH_TRAVERSAL, f"Escapes root: {relative_path}")
        return candidate

    def read_notes(self) -> str:
        """Return raw contents of `notes.md`, or empty string if absent."""
        notes_path = self._confine(self._notes_rel)
        return notes_path.read_text(encoding="utf-8") if notes_path.exists() else ""

    def write_notes(self, content: str) -> Path:
        """Overwrite `notes.md` with normalized content."""
        notes_path = self._confine(self._notes_rel)
        notes_path.parent.mkdir(parents=True, exist_ok=True)
        normalized = content.rstrip() + ("\n" if content.strip() else "")
        notes_path.write_text(normalized, encoding="utf-8")
        return notes_path

    def read_sections(self) -> dict[str, str]:
        """Return ordered mapping of section title to section body."""
        _, sections = _parse_markdown_sections(self.read_notes())
        return dict(sections)

    def get_section(self, section: str) -> str | None:
        """Return body for matching section heading, case-insensitively."""
        target = section.lstrip("#").strip().casefold()
        for title, body in self.read_sections().items():
            if title.casefold() == target:
                return body
        return None

    def upsert_section(self, section: str, body: str) -> Path:
        """Insert or replace a `## section` in `notes.md` without duplicating."""
        clean_title = section.lstrip("#").strip()
        if not clean_title:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Section heading required.")
        preamble, sections = _parse_markdown_sections(self.read_notes())
        target = clean_title.casefold()
        updated: list[tuple[str, str]] = []
        replaced = False
        for old_title, old_body in sections:
            if old_title.casefold() == target:
                if not replaced:
                    updated.append((clean_title, body.strip()))
                    replaced = True
            else:
                updated.append((old_title, old_body))
        if not replaced:
            updated.append((clean_title, body.strip()))
        return self.write_notes(_render_markdown_sections(preamble, updated))

    def delete_section(self, section: str) -> bool:
        """Remove a matching section from `notes.md`; returns True if removed."""
        target = section.lstrip("#").strip().casefold()
        preamble, sections = _parse_markdown_sections(self.read_notes())
        kept = [(t, b) for t, b in sections if t.casefold() != target]
        if len(kept) == len(sections):
            return False
        self.write_notes(_render_markdown_sections(preamble, kept))
        return True

    def save_finding(
        self, slug: str, content: str, *, title: str | None = None
    ) -> Path:
        """Write or overwrite a finding document under `findings/<slug>.md`."""
        finding_path = self._confine(f"{self._findings_rel}/{_normalize_slug(slug)}")
        finding_path.parent.mkdir(parents=True, exist_ok=True)
        body = content.strip()
        if title and not body.startswith("# "):
            body = f"# {title.strip()}\n\n{body}"
        finding_path.write_text(body + ("\n" if body else ""), encoding="utf-8")
        return finding_path

    def read_finding(self, slug: str) -> str:
        """Read a finding document by slug or raise FileNotFoundError."""
        path = self._confine(f"{self._findings_rel}/{_normalize_slug(slug)}")
        return path.read_text(encoding="utf-8")

    def list_findings(self) -> list[str]:
        """Return sorted stems of markdown files under `findings/`."""
        dir_path = self._confine(self._findings_rel)
        if not dir_path.is_dir():
            return []
        return sorted(p.stem for p in dir_path.glob("*.md") if p.is_file())

    def list_entries(self) -> list[NoteEntry]:
        """Collect all note sections and findings as NoteEntry records."""
        entries: list[NoteEntry] = []
        notes_path = self._confine(self._notes_rel)
        if notes_path.is_file():
            mtime = datetime.fromtimestamp(notes_path.stat().st_mtime, tz=UTC)
            for title, body in self.read_sections().items():
                if body.strip():
                    entries.append(
                        NoteEntry(
                            key=f"{self._notes_rel}#{title}",
                            title=title,
                            content=body,
                            path=self._notes_rel,
                            updated_at=mtime,
                        )
                    )
        dir_path = self._confine(self._findings_rel)
        if dir_path.is_dir():
            for path in sorted(dir_path.glob("*.md")):
                if not path.is_file():
                    continue
                mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
                rel = f"{self._findings_rel}/{path.name}"
                text = path.read_text(encoding="utf-8").strip()
                entries.append(NoteEntry(rel, path.stem, text, rel, mtime))
        return entries

    def select_for_context(
        self,
        query: str,
        *,
        max_items: int = 5,
        max_chars: int = 4_000,
        min_score: float | None = None,
    ) -> list[NoteEntry]:
        """Return top relevant notes/findings bounded by item count and chars."""
        entries = self.list_entries()
        if not entries:
            return []
        by_key = {entry.key: entry for entry in entries}
        candidates = [
            MemoryItem(e.key, e.title, e.content, e.path, e.updated_at) for e in entries
        ]
        ranked = rank_relevant(query, candidates, top_k=max_items, min_score=min_score)
        selected: list[NoteEntry] = []
        used_chars = 0
        for scored in ranked:
            entry = by_key[scored.item.item_id]
            cost = len(entry.title) + len(entry.content) + 16
            if selected and used_chars + cost > max_chars:
                continue
            selected.append(entry)
            used_chars += cost
        return selected

    @staticmethod
    def format_entries(entries: Sequence[NoteEntry]) -> list[str]:
        """Format selected NoteEntry objects as note strings for prompt layout."""
        return [f"### {e.title} ({e.path})\n{e.content}" for e in entries]
