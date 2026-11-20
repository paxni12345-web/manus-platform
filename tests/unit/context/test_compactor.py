"""Unit tests for packages/context/compactor.py."""

from __future__ import annotations

import asyncio

from packages.context.compactor import ContextCompactor
from packages.contracts.llm import (
    LLMMessage,
    LLMRequest,
    LLMResponse,
    LLMRole,
    StopReason,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    Usage,
    validate_tool_pairs,
)
from packages.contracts.plan import Plan, TodoItem, TodoStatus


class _StubProvider:
    @property
    def name(self) -> str:
        return "stub"

    async def chat(self, request: LLMRequest) -> LLMResponse:
        return LLMResponse(
            content=[TextBlock(text="Compacted older DB troubleshooting turns.")],
            stop_reason=StopReason.end_turn,
            usage=Usage(tokens_in=50, tokens_out=15),
            model=request.model,
        )


def _build_heavy_history() -> list[LLMMessage]:
    return [
        LLMMessage(
            role=LLMRole.user,
            content=[
                TextBlock(
                    text="Debug packages/db/engine.py timeout " + ("detail " * 140)
                )
            ],
        ),
        LLMMessage(
            role=LLMRole.assistant,
            content=[
                ToolUseBlock(
                    id="call_1",
                    name="read_file",
                    input={"path": "packages/db/engine.py"},
                )
            ],
        ),
        LLMMessage(
            role=LLMRole.user,
            content=[
                ToolResultBlock(
                    tool_use_id="call_1",
                    content="ConnectionRefusedError: port 5432\n" + ("log " * 140),
                    is_error=True,
                )
            ],
        ),
        LLMMessage(
            role=LLMRole.assistant,
            content=[
                TextBlock(
                    text="Inspected packages/db/unit_of_work.py " + ("note " * 140)
                )
            ],
        ),
        LLMMessage(
            role=LLMRole.assistant,
            content=[
                ToolUseBlock(
                    id="call_2",
                    name="run_tests",
                    input={"target": "tests/unit/db/test_engine.py"},
                )
            ],
        ),
        LLMMessage(
            role=LLMRole.user,
            content=[
                ToolResultBlock(tool_use_id="call_2", content="2 passed in recent run")
            ],
        ),
    ]


def test_compactor_skips_when_under_threshold() -> None:
    """No compaction occurs when utilization stays below 70%."""
    compactor = ContextCompactor(context_window=50_000, compaction_threshold=0.70)
    short = [LLMMessage(role=LLMRole.user, content=[TextBlock(text="Hello")])]
    result = asyncio.run(
        compactor.compact(short, compaction_prompt="Summarize", goal="Say hello")
    )
    assert result.compacted is False
    assert result.stage == "none"
    assert result.messages == short


def test_compactor_preserves_must_keep_data_and_reduces_tokens() -> None:
    """After compaction, goal/plan/facts/paths/errors remain and tokens shrink."""
    compactor = ContextCompactor(
        provider=_StubProvider(),  # type: ignore[arg-type]
        context_window=600,
        compaction_threshold=0.70,
        keep_recent_messages=2,
        min_recent_turns=1,
    )
    history = _build_heavy_history()
    plan = Plan(
        items=[
            TodoItem(id="1", text="Fix Postgres pool", status=TodoStatus.in_progress),
            TodoItem(id="2", text="Run migrations", status=TodoStatus.pending),
        ]
    )

    result = asyncio.run(
        compactor.compact(
            history,
            compaction_prompt="Summarize accurately.",
            system_prompt="Agent instructions",
            goal="Fix database pooling",
            plan=plan,
            facts=["Postgres runs on port 5432"],
            file_paths=["packages/config/limits.py"],
            errors=["OperationalError: pool exhausted"],
        )
    )

    assert result.compacted is True
    assert result.stage == "summarize"
    assert result.after.history_tokens < result.before.history_tokens
    assert result.after.total_tokens < result.before.total_tokens
    validate_tool_pairs(result.messages, require_complete=True)

    rendered = "\n".join(
        b.text if isinstance(b, TextBlock) else str(b.content)
        for m in result.messages
        for b in m.content
        if isinstance(b, (TextBlock, ToolResultBlock))
    )
    for required in (
        "Fix database pooling",
        "Fix Postgres pool",
        "Postgres runs on port 5432",
        "packages/db/engine.py",
        "packages/config/limits.py",
        "ConnectionRefusedError: port 5432",
        "OperationalError: pool exhausted",
    ):
        assert required in rendered
