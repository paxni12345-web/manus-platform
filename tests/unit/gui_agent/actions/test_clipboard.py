"""Unit tests for `packages.gui_agent.actions.clipboard`."""

from __future__ import annotations

import pytest

from packages.gui_agent.actions.clipboard import ClipboardManager


class _FakeClipboard:
    def __init__(self) -> None:
        self.data = ""

    async def read_text(self) -> str:
        return self.data

    async def write_text(self, text: str) -> None:
        self.data = text


async def test_clipboard_does_not_leak_content_in_event_metadata() -> None:
    mgr = ClipboardManager(max_bytes=64)
    backend = _FakeClipboard()
    secret = "super-secret-token-12345"
    await mgr.write(backend, secret)
    meta = mgr.event_metadata(secret)
    assert meta["redacted"] is True
    assert secret not in str(meta)

    with pytest.raises(ValueError, match="exceeds"):
        await mgr.write(backend, "x" * 100)
