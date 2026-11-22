"""World state snapshot: captures files, open URLs, and variables at checkpoint."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field


class FileEntry(BaseModel):
    """Tracked file metadata at checkpoint time."""

    path: str = Field(min_length=1)
    sha256: str = Field(min_length=1)
    size_bytes: int = Field(ge=0)


class UrlEntry(BaseModel):
    """Tracked open URL state at checkpoint time."""

    url: str = Field(min_length=1)
    content_hash: str = Field(min_length=1)
    title: str = ""


class WorldStateSnapshot(BaseModel):
    """Serializable snapshot of external world dependencies at a checkpoint."""

    checkpoint_id: str = Field(min_length=1)
    captured_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    files: dict[str, FileEntry] = Field(default_factory=dict)
    urls: dict[str, UrlEntry] = Field(default_factory=dict)
    variables: dict[str, str] = Field(default_factory=dict)

    @classmethod
    def from_paths(
        cls,
        checkpoint_id: str,
        paths: list[Path],
        *,
        urls: dict[str, UrlEntry] | None = None,
        variables: dict[str, str] | None = None,
    ) -> WorldStateSnapshot:
        """Build a WorldStateSnapshot by hashing existing files on disk."""
        file_map: dict[str, FileEntry] = {}
        for path in paths:
            if path.exists() and path.is_file():
                data = path.read_bytes()
                digest = hashlib.sha256(data).hexdigest()
                file_map[str(path)] = FileEntry(
                    path=str(path),
                    sha256=digest,
                    size_bytes=len(data),
                )
        return cls(
            checkpoint_id=checkpoint_id,
            files=file_map,
            urls=dict(urls or {}),
            variables=dict(variables or {}),
        )
