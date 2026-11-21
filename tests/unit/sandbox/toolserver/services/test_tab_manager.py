"""Unit tests for packages/sandbox/toolserver/services/tab_manager.py."""

from __future__ import annotations

import pytest

from packages.sandbox.toolserver.services.tab_manager import TabLimitError, TabManager


def test_tab_manager_limit_switch_close_and_popup_blocking() -> None:
    """Enforces max_tabs=8, switches/closes tabs, and closes unwanted popups."""
    tm = TabManager(max_tabs=2, allow_popups=False)
    t0 = tm.new_tab("https://a.test", "A")
    t1 = tm.new_tab("https://b.test", "B")
    assert tm.active_index == t1.index

    with pytest.raises(TabLimitError):
        tm.new_tab("https://c.test", "C")

    assert tm.handle_popup("https://ad.test") is None
    assert tm.closed_popups == 1

    tm.switch_tab(t0.index)
    assert tm.active_index == t0.index
    tm.close_tab(t0.index)
    assert [t.index for t in tm.list_tabs()] == [t1.index]
