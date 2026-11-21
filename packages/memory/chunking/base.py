"""Chunker Protocol and TextChunk model.

Callers: ingestion pipeline and format-specific chunkers.
Constraints: Chunks carry 0-based ordinal and optional metadata (heading, page, span).
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from pydantic import BaseModel, Field

from packages.contracts.common import JsonDict


class TextChunk(BaseModel):
    """Single chunk produced from a document or memory item."""

    ordinal: int = Field(ge=0)
    text: str = Field(min_length=1)
    metadata: JsonDict = Field(default_factory=dict)


@runtime_checkable
class Chunker(Protocol):
    """Port for splitting text into ordered TextChunk instances."""

    def chunk(self, text: str, *, source_id: str = "") -> list[TextChunk]:
        """Split text into bounded chunks preserving logical boundaries."""


__all__ = ["Chunker", "TextChunk"]
