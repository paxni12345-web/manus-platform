"""Bounded browser tab and popup manager (max_tabs <= 8).

Callers: browser_controller, browser_tabs tool, and unit tests.
Constraints: Pure Python + stdlib; blocks unwanted popups; <130 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass, field


class TabLimitError(RuntimeError):
    """Raised when opening a tab would exceed max_tabs."""


class TabNotFoundError(KeyError):
    """Raised when referencing a non-existent tab index."""


@dataclass
class TabInfo:
    """Metadata for one tracked browser tab."""

    index: int
    url: str = "about:blank"
    title: str = ""
    is_popup: bool = False


@dataclass
class TabManager:
    """Tracks open tabs, enforces max_tabs <= 8, and closes unwanted popups."""

    max_tabs: int = 8
    allow_popups: bool = False
    _tabs: dict[int, TabInfo] = field(default_factory=dict)
    _active_index: int | None = None
    _next_index: int = 0
    closed_popups: int = 0

    def list_tabs(self) -> list[TabInfo]:
        """Return ordered list of open tabs."""
        return [self._tabs[k] for k in sorted(self._tabs)]

    @property
    def active_index(self) -> int | None:
        """Return active tab index or None."""
        return self._active_index

    def new_tab(self, url: str = "about:blank", title: str = "") -> TabInfo:
        """Open a new tab and make it active, raising TabLimitError if at capacity."""
        if len(self._tabs) >= self.max_tabs:
            raise TabLimitError(f"Tab limit ({self.max_tabs}) reached")
        idx = self._next_index
        self._next_index += 1
        info = TabInfo(index=idx, url=url, title=title)
        self._tabs[idx] = info
        self._active_index = idx
        return info

    def switch_tab(self, index: int) -> TabInfo:
        """Switch active tab to `index`."""
        if index not in self._tabs:
            raise TabNotFoundError(f"Tab {index} not found")
        self._active_index = index
        return self._tabs[index]

    def close_tab(self, index: int) -> None:
        """Close tab `index` and update active tab if needed."""
        if index not in self._tabs:
            raise TabNotFoundError(f"Tab {index} not found")
        del self._tabs[index]
        if self._active_index == index:
            self._active_index = next(iter(sorted(self._tabs)), None)

    def handle_popup(self, url: str, title: str = "") -> TabInfo | None:
        """Close unwanted popup immediately or track it if allow_popups is True."""
        if not self.allow_popups or len(self._tabs) >= self.max_tabs:
            self.closed_popups += 1
            return None
        info = self.new_tab(url=url, title=title)
        info.is_popup = True
        return info
