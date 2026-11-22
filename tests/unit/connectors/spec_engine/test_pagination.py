"""Unit tests for spec_engine.pagination caps across all strategies."""

from __future__ import annotations

from typing import Any

import pytest

from packages.connectors.spec_engine.pagination import PageResponse, paginate_spec
from packages.connectors.spec_engine.schema import SpecPaginationConfig


@pytest.mark.parametrize(
    "strategy",
    ["cursor", "next_token", "page", "offset", "link_header"],
)
async def test_pagination_enforces_max_pages_and_max_items(strategy: str) -> None:
    cfg = SpecPaginationConfig(
        strategy=strategy,  # type: ignore[arg-type]
        max_pages=2,
        max_items=3,
        page_size=2,
    )
    calls = 0

    async def _fetch(params: dict[str, Any], next_url: str | None) -> PageResponse:
        nonlocal calls
        calls += 1
        return PageResponse(
            body={
                "items": [{"id": calls * 10 + 1}, {"id": calls * 10 + 2}],
                "next_cursor": f"cur-{calls}",
            },
            headers={
                "Link": f'<https://api.example.com/items?p={calls + 1}>; rel="next"'
            },
        )

    res = await paginate_spec(cfg, _fetch)
    assert len(res.items) == 3
    assert res.pages_fetched <= 2
    assert res.truncated is True
