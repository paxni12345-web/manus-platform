"""Exact span/page Citation builder from retrieved chunk metadata.

Callers: HybridRetriever, MemoryService, and unit tests.
Constraints: Preserves source_id, title, url/path, page >= 1, and span.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from packages.contracts.memory import Citation


def build_citation(
    *,
    source_id: str,
    text: str,
    metadata: Mapping[str, Any] | None = None,
) -> Citation:
    """Build a canonical Citation from chunk text and stored metadata."""
    meta = metadata or {}
    title = str(meta.get("title") or meta.get("heading_path") or source_id)
    url = str(meta["url"]) if meta.get("url") else None
    path = str(meta["path"]) if meta.get("path") else None
    raw_page = meta.get("page")
    page = int(raw_page) if isinstance(raw_page, int) and raw_page >= 1 else None
    span = str(meta["span"]) if meta.get("span") else text[:120].strip() or None
    return Citation(
        source_id=source_id,
        title=title,
        url=url,
        path=path,
        page=page,
        span=span,
    )


__all__ = ["build_citation"]
