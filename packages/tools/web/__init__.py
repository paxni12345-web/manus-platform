"""Web content extraction and search provider exports.

Callers: web_search, web_fetch, and packages/tools unit tests.
Constraints: Pure re-exports only; no network I/O at import time.
"""

from packages.tools.web.html_cleaner import CleanedHtml, clean_html, html_to_markdown
from packages.tools.web.search_providers.base import (
    SearchError,
    SearchProvider,
    SearchResult,
)
from packages.tools.web.search_providers.brave import BraveSearchProvider
from packages.tools.web.search_providers.searxng import SearxngSearchProvider
from packages.tools.web.search_providers.serper import SerperSearchProvider
from packages.tools.web.search_providers.tavily import TavilySearchProvider

__all__ = [
    "BraveSearchProvider",
    "CleanedHtml",
    "SearchError",
    "SearchProvider",
    "SearchResult",
    "SearxngSearchProvider",
    "SerperSearchProvider",
    "TavilySearchProvider",
    "clean_html",
    "html_to_markdown",
]
