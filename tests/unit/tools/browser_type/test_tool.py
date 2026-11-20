"""Unit tests for `packages.tools.browser_type`.

Callers: Pytest unit suite for Batch B23 browser tools.
Constraints: Verifies secret scrubbing block, non-input rejection, and typing flags.
"""

from __future__ import annotations

from typing import Any, cast

import pytest

from packages.tools.base import SandboxPort, ToolContext
from packages.tools.browser_type import BrowserTypeArgs, BrowserTypeTool, build_tool
from packages.tools.errors import PolicyDenied, ToolArgumentError


class _FakeSandbox:
    task_id = "task-type-1"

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
            "url": "https://example.com/form",
            "title": "Form Page",
        }


@pytest.mark.asyncio
async def test_type_into_input_with_clear_and_submit() -> None:
    sandbox = _FakeSandbox()
    ctx = ToolContext(
        task_id="t1",
        step_id="s1",
        sandbox=cast(SandboxPort, sandbox),
        extra={
            "browser_snapshot": {
                "url": "https://example.com/form",
                "elements": [
                    {
                        "index": 0,
                        "tag": "input",
                        "type": "text",
                        "selector": "#query",
                    },
                ],
                "stale": False,
            }
        },
    )
    tool = BrowserTypeTool()

    res = await tool.run(
        BrowserTypeArgs(
            index=0,
            text="manus architecture",
            clear=True,
            submit=True,
        ),
        ctx,
    )
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["typed_length"] == len("manus architecture")
    assert res.output["clear"] is True
    assert res.output["submit"] is True
    assert '<tool_result untrusted="true"' in res.output["content"]
    assert sandbox.calls == [
        (
            "type",
            {
                "action": "type",
                "index": 0,
                "selector": "#query",
                "text": "manus architecture",
                "clear": True,
                "submit": True,
            },
        )
    ]


@pytest.mark.asyncio
async def test_type_rejects_non_input_element() -> None:
    sandbox = _FakeSandbox()
    ctx = ToolContext(
        task_id="t1",
        step_id="s1",
        sandbox=cast(SandboxPort, sandbox),
        extra={
            "browser_snapshot": {
                "url": "https://example.com/form",
                "elements": [
                    {"index": 0, "tag": "button", "text": "Submit"},
                ],
                "stale": False,
            }
        },
    )
    tool = build_tool()

    with pytest.raises(ToolArgumentError, match="not a typable input"):
        await tool.run({"index": 0, "text": "hello"}, ctx)
    assert sandbox.calls == []


@pytest.mark.asyncio
async def test_type_blocks_detected_secret_or_known_secret() -> None:
    sandbox = _FakeSandbox()
    ctx = ToolContext(
        task_id="t1",
        step_id="s1",
        sandbox=cast(SandboxPort, sandbox),
        extra={"known_secrets": ["my-custom-vault-secret-999"]},
    )
    tool = build_tool()

    with pytest.raises(PolicyDenied):
        await tool.run(
            {
                "index": 0,
                "text": "Bearer sk-ant-api03-1234567890abcdefghijklmnop",
            },
            ctx,
        )

    with pytest.raises(PolicyDenied):
        await tool.run(
            {"index": 0, "text": "token=my-custom-vault-secret-999"},
            ctx,
        )
    assert sandbox.calls == []
