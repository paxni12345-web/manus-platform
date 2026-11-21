"""Unit tests for `packages.connectors.pagination`."""

from __future__ import annotations

import pytest

from packages.connectors.pagination import paginate_cursor, paginate_offset


@pytest.mark.asyncio
async def test_pagination_caps_max_items_and_pages() -> None:
    pages = {
        None: ([1, 2, 3], "p2"),
        "p2": ([4, 5, 6], "p3"),
        "p3": ([7, 8, 9], None),
    }

    async def _fetch_cursor(cursor: str | None) -> tuple[list[int], str | None]:
        return pages[cursor]

    collected = [
        item async for item in paginate_cursor(_fetch_cursor, max_pages=5, max_items=4)
    ]
    assert collected == [1, 2, 3, 4]

    async def _fetch_offset(offset: int, limit: int) -> list[int]:
        return list(range(offset, offset + limit))

    offset_items = [
        item
        async for item in paginate_offset(
            _fetch_offset, page_size=3, max_pages=2, max_items=10
        )
    ]
    assert offset_items == [0, 1, 2, 3, 4, 5]
