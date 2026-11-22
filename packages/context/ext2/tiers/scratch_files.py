"""Scratch files tier: external notes.md, todo.md, findings.md on disk."""

from __future__ import annotations

from pathlib import Path

STANDARD_FILES = ("notes.md", "todo.md", "findings.md")


class ScratchFiles:
    """Manages external markdown scratchpad files that survive restarts/resume."""

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def _resolve(self, filename: str) -> Path:
        clean = Path(filename).name
        if clean != filename or not clean:
            raise ValueError(f"Scratch filename must be a plain filename: {filename!r}")
        return self.root_dir / clean

    def write(self, filename: str, content: str) -> Path:
        """Overwrite a scratch file with content."""
        path = self._resolve(filename)
        path.write_text(content, encoding="utf-8")
        return path

    def append(self, filename: str, line: str) -> Path:
        """Append a line to a scratch file, creating it if missing."""
        path = self._resolve(filename)
        existing = path.read_text(encoding="utf-8") if path.exists() else ""
        sep = "\n" if existing and not existing.endswith("\n") else ""
        path.write_text(f"{existing}{sep}{line}\n", encoding="utf-8")
        return path

    def read(self, filename: str) -> str:
        """Read a scratch file or return empty string if absent."""
        path = self._resolve(filename)
        if not path.exists():
            return ""
        return path.read_text(encoding="utf-8")

    def restore_on_resume(self) -> dict[str, str]:
        """Load all non-empty scratch files for session resumption."""
        restored: dict[str, str] = {}
        for path in sorted(self.root_dir.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            if text.strip():
                restored[path.name] = text
        return restored
