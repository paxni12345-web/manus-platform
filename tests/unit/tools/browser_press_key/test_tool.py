"""Unit tests for `packages.tools.browser_press_key`.

Callers: Pytest unit suite for Batch B23 browser tools.
Constraints: Tests allowed keys/chords and rejection of keys outside allowlist.
"""

from __future__ import annotations

from typing import Any, cast

import pytest

from packages.tools.base import SandboxPort, ToolContext
from packages.tools.browser_press_key import (
    BrowserPressKeyArgs,
    BrowserPressKeyTool,
    build_tool,
    is_key_allowed,
)
from packages.tools.errors import PolicyDenied


class _FakeSandbox:
    task_id = "task-key-1"

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any] | None]] = []

    async def browser(
        self,
        action: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.calls.append((action, payload))
        return {
            "ok": True,
            "url": "https://example.com/app",
            "title": "App",
        }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("key", "modifiers", "expected_chord"),
    [
        ("Enter", [], "Enter"),
        ("Escape", [], "Escape"),
        ("Tab", ["Shift"], "Shift+Tab"),
        ("a", ["Control"], "Control+a"),
        ("ArrowDown", ["Alt"], "Alt+ArrowDown"),
        ("PageDown", [], "PageDown"),
    ],
)
async def test_press_allowed_keys_and_modifiers(
    key: str,
    modifiers: list[str],
    expected_chord: str,
) -> None:
    sandbox = _FakeSandbox()
    ctx = ToolContext(task_id="t1", step_id="s1", sandbox=cast(SandboxPort, sandbox))
    tool = BrowserPressKeyTool()

    res = await tool.run({"key": key, "modifiers": modifiers}, ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["chord"] == expected_chord
    assert '<tool_result untrusted="true"' in res.output["content"]
    assert sandbox.calls[-1] == (
        "key",
        {
            "action": "key",
            "key": expected_chord,
            "raw_key": key,
            "modifiers": modifiers,
        },
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "disallowed_key",
    [
        "LaunchMail",
        "PowerOff",
        "<script>",
        "Control+Alt+Delete",
        "; rm -rf /",
    ],
)
async def test_press_rejects_disallowed_keys(disallowed_key: str) -> None:
    sandbox = _FakeSandbox()
    ctx = ToolContext(task_id="t1", step_id="s1", sandbox=cast(SandboxPort, sandbox))
    tool = build_tool()

    assert is_key_allowed(disallowed_key) is False
    with pytest.raises(PolicyDenied):
        await tool.run(BrowserPressKeyArgs(key=disallowed_key), ctx)
    assert sandbox.calls == []
