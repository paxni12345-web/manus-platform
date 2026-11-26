"""Unit tests for session-scoped UiMemory."""

from __future__ import annotations

from packages.gui_agent.planner.ui_memory import UiMemory


def test_ui_memory_reuse_and_invalidation() -> None:
    memory = UiMemory()
    assert memory.lookup("libreoffice", "File") is None

    first = memory.remember("LibreOffice", "File", 24, 14, target_ref="menu-file")
    assert first.hits == 1

    second = memory.remember("libreoffice", "file", 24, 14, target_ref="menu-file")
    assert second.hits == 2

    reused = memory.lookup("libreoffice", "File")
    assert reused is not None
    assert (reused.x, reused.y) == (24, 14)

    removed = memory.invalidate_app("libreoffice")
    assert removed == 1
    assert memory.lookup("libreoffice", "File") is None
