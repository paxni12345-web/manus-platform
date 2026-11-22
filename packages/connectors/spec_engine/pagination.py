"""Spec-driven pagination strategies with hard page and item caps.

Callers: SpecConnector tool execution.
Constraints: Supports cursor, page, offset, link_header, next_token, and none;
always enforces max_pages and max_items bounds.
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Final

import jmespath  # type: ignore[import-untyped]

from packages.connectors.spec_engine.schema import SpecPaginationConfig

_LINK_NEXT_RE: Final[re.Pattern[str]] = re.compile(
    r'<([^>]+)>\s*;\s*[^,]*rel\s*=\s*"?next"?', re.IGNORECASE
)


@dataclass(frozen=True, slots=True)
class PageResponse:
    """Single HTTP page payload and headers returned by a fetch callback."""

    body: Any
    headers: dict[str, str]


@dataclass(frozen=True, slots=True)
class PaginatedResult:
    """Bounded aggregated result across paginated API calls."""

    items: list[Any]
    pages_fetched: int
    truncated: bool


def _extract_path(data: Any, expr: str) -> Any:
    if not expr or data is None:
        return data
    normalized = expr[2:] if expr.startswith("$.") else expr
    if normalized == "$":
        return data
    return jmespath.search(normalized, data)


def parse_next_link_header(headers: dict[str, str]) -> str | None:
    """Extract rel='next' URL from an RFC 5988 Link header."""
    for key, val in headers.items():
        if key.lower() == "link":
            match = _LINK_NEXT_RE.search(val)
            if match:
                return match.group(1)
    return None


async def paginate_spec(
    config: SpecPaginationConfig,
    fetch_page: Callable[[dict[str, Any], str | None], Awaitable[PageResponse]],
) -> PaginatedResult:
    """Fetch pages according to SpecPaginationConfig up to max_pages/max_items."""
    if config.strategy == "none":
        page = await fetch_page({}, None)
        raw_items = _extract_path(page.body, config.items_path)
        items = list(raw_items) if isinstance(raw_items, list) else [page.body]
        truncated = len(items) > config.max_items
        return PaginatedResult(
            items=items[: config.max_items],
            pages_fetched=1,
            truncated=truncated,
        )

    collected: list[Any] = []
    pages_fetched = 0
    cursor: str | None = None
    next_url: str | None = None
    truncated = False

    for page_idx in range(config.max_pages):
        extra_params: dict[str, Any] = {}
        if config.strategy in {"cursor", "next_token"}:
            if cursor is not None:
                extra_params[config.param_name] = cursor
            extra_params[config.limit_param] = config.page_size
        elif config.strategy == "page":
            extra_params[config.param_name or "page"] = page_idx + 1
            extra_params[config.limit_param] = config.page_size
        elif config.strategy == "offset":
            extra_params[config.param_name or "offset"] = page_idx * config.page_size
            extra_params[config.limit_param] = config.page_size

        page = await fetch_page(extra_params, next_url)
        pages_fetched += 1

        raw_items = _extract_path(page.body, config.items_path)
        page_items = list(raw_items) if isinstance(raw_items, list) else []

        for item in page_items:
            if len(collected) >= config.max_items:
                truncated = True
                return PaginatedResult(
                    items=collected,
                    pages_fetched=pages_fetched,
                    truncated=True,
                )
            collected.append(item)

        if config.strategy in {"cursor", "next_token"}:
            next_val = _extract_path(page.body, config.cursor_path)
            if not next_val:
                break
            cursor = str(next_val)
        elif config.strategy == "link_header":
            link = parse_next_link_header(page.headers)
            if not link:
                break
            next_url = link
        elif config.strategy in {"page", "offset"}:
            if len(page_items) < config.page_size:
                break
    else:
        truncated = True

    return PaginatedResult(
        items=collected,
        pages_fetched=pages_fetched,
        truncated=truncated,
    )


__all__ = [
    "PageResponse",
    "PaginatedResult",
    "paginate_spec",
    "parse_next_link_header",
]
