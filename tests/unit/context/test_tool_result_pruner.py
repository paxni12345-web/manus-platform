"""Unit tests for packages/context/tool_result_pruner.py."""

from __future__ import annotations

from packages.context.tool_result_pruner import prune_old_tool_results
from packages.contracts.llm import (
    ImageBlock,
    LLMMessage,
    LLMRole,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
)


def test_aged_images_replaced_while_recent_images_kept() -> None:
    """Old `ImageBlock`s become text descriptions; recent messages stay intact."""
    messages = [
        LLMMessage(
            role=LLMRole.user,
            content=[
                TextBlock(text="Old screenshot"),
                ImageBlock(media_type="image/png", data_or_ref="s3://old.png"),
            ],
        ),
        LLMMessage(
            role=LLMRole.assistant,
            content=[TextBlock(text="Analyzing old frame")],
        ),
        LLMMessage(
            role=LLMRole.user,
            content=[
                TextBlock(text="Latest screenshot"),
                ImageBlock(media_type="image/png", data_or_ref="s3://new.png"),
            ],
        ),
    ]

    result = prune_old_tool_results(messages, keep_recent_messages=2)
    assert result.pruned_images == 1
    assert isinstance(result.messages[0].content[1], TextBlock)
    assert "image/png" in result.messages[0].content[1].text
    assert isinstance(result.messages[2].content[1], ImageBlock)


def test_aged_tool_results_truncated_and_recent_only_hard_capped() -> None:
    """Old large results shrink to `aged_max_chars`; recent ones hit only hard cap."""
    old_long = "OLD-" + ("x" * 1200)
    recent_mid = "REC-" + ("y" * 1000)
    messages = [
        LLMMessage(
            role=LLMRole.assistant,
            content=[ToolUseBlock(id="c1", name="bash", input={"cmd": "ls"})],
        ),
        LLMMessage(
            role=LLMRole.user,
            content=[ToolResultBlock(tool_use_id="c1", content=old_long)],
        ),
        LLMMessage(
            role=LLMRole.assistant,
            content=[ToolUseBlock(id="c2", name="bash", input={"cmd": "pwd"})],
        ),
        LLMMessage(
            role=LLMRole.user,
            content=[ToolResultBlock(tool_use_id="c2", content=recent_mid)],
        ),
    ]

    result = prune_old_tool_results(
        messages,
        keep_recent_messages=2,
        aged_max_chars=200,
        hard_cap_bytes=4096,
    )
    assert result.pruned_tool_results == 1
    assert result.saved_chars > 500

    old_block = result.messages[1].content[0]
    recent_block = result.messages[3].content[0]
    assert isinstance(old_block, ToolResultBlock)
    assert isinstance(recent_block, ToolResultBlock)
    assert isinstance(old_block.content, str)
    assert "pruned" in old_block.content
    assert len(old_block.content) < len(old_long) // 3
    assert recent_block.content == recent_mid
