"""Browser key press tool enforcing a strict keyboard key allowlist.

Callers: Agent tool runner and built-in tool catalog (`packages/tools/catalog.py`).
Constraints: Rejects keys outside `ALLOWED_NAMED_KEYS` or single alphanumeric chars.
"""

from __future__ import annotations

from typing import Any, Final, cast

from packages.contracts.tool import ToolResult, ToolSpec
from packages.security.untrusted_wrapper import escape_untrusted_tags, wrap_untrusted
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import PolicyDenied
from packages.tools.sandbox_binding import SandboxBinding

from .schema import TOOL_SPEC, BrowserPressKeyArgs

ALLOWED_NAMED_KEYS: Final[frozenset[str]] = frozenset(
    {
        "Enter",
        "Tab",
        "Escape",
        "Backspace",
        "Delete",
        "Space",
        "ArrowUp",
        "ArrowDown",
        "ArrowLeft",
        "ArrowRight",
        "PageUp",
        "PageDown",
        "Home",
        "End",
        "Insert",
        "F1",
        "F2",
        "F3",
        "F4",
        "F5",
        "F6",
        "F7",
        "F8",
        "F9",
        "F10",
        "F11",
        "F12",
    }
)


def is_key_allowed(key: str) -> bool:
    """Return True if `key` is an allowed named key or single ASCII alphanumeric."""
    if key in ALLOWED_NAMED_KEYS:
        return True
    return len(key) == 1 and key.isascii() and key.isalnum()


class BrowserPressKeyTool(Tool):
    """Send an allowlisted keyboard key press with optional modifiers to browser."""

    args_model = BrowserPressKeyArgs
    args_schema = BrowserPressKeyArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self,
        args: BrowserPressKeyArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, BrowserPressKeyArgs)
            else cast(BrowserPressKeyArgs, self.validate_args(args))
        )

        if not is_key_allowed(parsed.key):
            raise PolicyDenied(
                f"Key {parsed.key!r} is not permitted by the browser key allowlist.",
                policy="browser_key_allowlist",
                details={"key": parsed.key},
            )

        chord = (
            "+".join([*parsed.modifiers, parsed.key])
            if parsed.modifiers
            else parsed.key
        )
        sandbox = SandboxBinding.from_context(ctx)
        raw = await sandbox.browser(
            "key",
            {
                "action": "key",
                "key": chord,
                "raw_key": parsed.key,
                "modifiers": list(parsed.modifiers),
            },
        )

        url = str(raw.get("url") or "about:blank")
        title = str(raw.get("title") or "")
        safe_title = escape_untrusted_tags(title)
        summary = f"Pressed key {chord!r} on {url}"
        wrapped = wrap_untrusted(summary, source=url)

        return ToolResult(
            ok=True,
            output={
                "url": url,
                "title": safe_title,
                "key": parsed.key,
                "modifiers": list(parsed.modifiers),
                "chord": chord,
                "content": wrapped,
            },
        )


TOOL = BrowserPressKeyTool()


def build_tool() -> BrowserPressKeyTool:
    """Construct the default BrowserPressKeyTool instance."""
    return BrowserPressKeyTool()


__all__ = [
    "ALLOWED_NAMED_KEYS",
    "TOOL",
    "BrowserPressKeyTool",
    "build_tool",
    "is_key_allowed",
]
