"""Keyboard controller supporting Thai/Unicode via clipboard or IME and hotkeys."""

from __future__ import annotations

from packages.gui_agent.actions.clipboard import ClipboardBackend, ClipboardManager
from packages.gui_agent.actions.executor import ActionBackend, ActionExecutor
from packages.gui_agent.types import Action, ActionKind, ActionResult


def _has_non_ascii(text: str) -> bool:
    return any(ord(ch) > 127 for ch in text)


class KeyboardController:
    """Handles Unicode/Thai text entry and keyboard shortcuts."""

    def __init__(self, clipboard: ClipboardManager | None = None) -> None:
        self.clipboard = clipboard or ClipboardManager()

    def build_hotkey(self, *keys: str) -> Action:
        """Build a hotkey `Action` from one or more key names."""
        if not keys:
            raise ValueError("At least one key must be provided")
        return Action(kind=ActionKind.key, keys=tuple(keys))

    def build_type_action(self, text: str, target_ref: str | None = None) -> Action:
        """Build a direct `type` action for ASCII or IME-handled text."""
        return Action(kind=ActionKind.type, text=text, target_ref=target_ref)

    async def type_text(
        self,
        executor: ActionExecutor,
        backend: ActionBackend,
        text: str,
        clipboard_backend: ClipboardBackend | None = None,
        target_ref: str | None = None,
    ) -> ActionResult:
        """Type `text`, using clipboard paste for non-ASCII when available."""
        if _has_non_ascii(text) and clipboard_backend is not None:
            await self.clipboard.write(clipboard_backend, text)
            return await executor.execute(backend, self.build_hotkey("Control_L", "v"))
        return await executor.execute(
            backend, self.build_type_action(text, target_ref=target_ref)
        )


__all__ = ["KeyboardController"]
