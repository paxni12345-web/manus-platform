"""Unit tests for `packages.gui_agent.actions.keyboard`."""

from __future__ import annotations

from packages.gui_agent.actions.executor import ActionExecutor
from packages.gui_agent.actions.keyboard import KeyboardController
from packages.gui_agent.types import Action, ActionKind, Observation


class _FakeClipboard:
    def __init__(self) -> None:
        self.value = ""

    async def read_text(self) -> str:
        return self.value

    async def write_text(self, text: str) -> None:
        self.value = text


class _FakeActionBackend:
    def __init__(self) -> None:
        self.actions: list[Action] = []

    async def dispatch(self, action: Action) -> None:
        self.actions.append(action)

    async def observe(self) -> Observation:
        return Observation(screenshot=b"typed")


async def test_keyboard_types_thai_via_clipboard_paste() -> None:
    clip = _FakeClipboard()
    backend = _FakeActionBackend()
    kb = KeyboardController()
    res = await kb.type_text(
        ActionExecutor(),
        backend,
        "สวัสดีประเทศไทย",
        clipboard_backend=clip,
    )
    assert res.ok is True
    assert clip.value == "สวัสดีประเทศไทย"
    assert backend.actions[0].kind == ActionKind.key
    assert backend.actions[0].keys == ("Control_L", "v")
