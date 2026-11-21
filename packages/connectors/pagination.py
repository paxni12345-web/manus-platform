"""Bounded cursor and offset pagination helpers for connector APIs.

Callers: Individual SaaS connector clients.
Constraints: Enforces hard max_pages and max_items caps to prevent runaway loops.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable


async def paginate_cursor[T](
    fetch_page: Callable[[str | None], Awaitable[tuple[list[T], str | None]]],
    *,
    max_pages: int = 10,
    max_items: int = 200,
) -> AsyncIterator[T]:
    """Yield items across cursor-paginated pages up to max_pages/max_items."""
    cursor: str | None = None
    emitted = 0
    for _ in range(max_pages):
        items, next_cursor = await fetch_page(cursor)
        for item in items:
            if emitted >= max_items:
                return
            yield item
            emitted += 1
        if not next_cursor:
            return
        cursor = next_cursor


async def paginate_offset[T](
    fetch_page: Callable[[int, int], Awaitable[list[T]]],
    *,
    page_size: int = 50,
    max_pages: int = 10,
    max_items: int = 200,
) -> AsyncIterator[T]:
    """Yield items across offset-paginated pages up to max_pages/max_items."""
    emitted = 0
    for page_idx in range(max_pages):
        offset = page_idx * page_size
        items = await fetch_page(offset, page_size)
        if not items:
            return
        for item in items:
            if emitted >= max_items:
                return
            yield item
            emitted += 1
        if len(items) < page_size:
            return


__all__ = ["paginate_cursor", "paginate_offset"]
