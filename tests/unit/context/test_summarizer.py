"""Unit tests for packages/context/summarizer.py."""

from __future__ import annotations

import asyncio

from packages.context.summarizer import (
    HistorySummarizer,
    SummaryResult,
    extractive_summarize,
    render_transcript,
)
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
)
from packages.contracts.plan import Plan, TodoItem, TodoStatus


class _FakeLLMProvider:
    """Minimal mock LLM provider matching `LLMProvider.chat` contract."""

    def __init__(self, reply_text: str) -> None:
        self._reply = reply_text
        self.requests: list[LLMRequest] = []

    @property
    def name(self) -> str:
        return "fake-llm"

    async def chat(self, request: LLMRequest) -> LLMResponse:
        """Record incoming request and return concise canned summary."""
        self.requests.append(request)
        return LLMResponse(
            content=[TextBlock(text=self._reply)],
            stop_reason=StopReason.end_turn,
            usage=Usage(tokens_in=100, tokens_out=25),
            model=request.model,
        )


def _sample_messages() -> list[LLMMessage]:
    return [
        LLMMessage(
            role=LLMRole.user,
            content=[TextBlock(text="Inspect packages/db/engine.py " + ("a " * 150))],
        ),
        LLMMessage(
            role=LLMRole.assistant,
            content=[
                ToolUseBlock(
                    id="u1", name="read_file", input={"path": "packages/db/engine.py"}
                )
            ],
        ),
        LLMMessage(
            role=LLMRole.user,
            content=[
                ToolResultBlock(
                    tool_use_id="u1",
                    content="ConnectionError on localhost:5432 " + ("b " * 150),
                    is_error=True,
                )
            ],
        ),
    ]


def test_summarizer_uses_mock_llm_and_compaction_prompt() -> None:
    """`HistorySummarizer` delegates to mock LLM using injected prompt and shrinks."""
    provider = _FakeLLMProvider("Goal active; engine.py failed on port 5432.")
    summarizer = HistorySummarizer(provider=provider)  # type: ignore[arg-type]
    plan = Plan(
        items=[
            TodoItem(id="1", text="Fix connection pool", status=TodoStatus.in_progress)
        ]
    )

    result = asyncio.run(
        summarizer.summarize(
            _sample_messages(),
            compaction_prompt="ADR-002 injected compaction prompt",
            goal="Stabilize DB pool",
            plan=plan,
            file_paths=["packages/db/engine.py"],
            recent_errors=["ConnectionError on localhost:5432"],
        )
    )

    assert len(provider.requests) == 1
    assert provider.requests[0].system == "ADR-002 injected compaction prompt"
    assert "Stabilize DB pool" in str(provider.requests[0].messages[0].content[0])
    assert result.used_llm is True
    assert result.summary == "Goal active; engine.py failed on port 5432."
    assert result.summary_chars < result.source_chars
    assert result.summary_tokens < result.source_tokens


def test_summarizer_callable_and_extractive_fallback() -> None:
    """Supports custom async callable and falls back deterministically when None."""
    calls: list[tuple[str, str]] = []

    async def fake_fn(system_prompt: str, payload: str) -> str:
        calls.append((system_prompt, payload))
        return "Short summary via callable."

    async def _run() -> tuple[SummaryResult, SummaryResult]:
        with_fn = HistorySummarizer(summarize_fn=fake_fn)
        fn_res = await with_fn.summarize(
            _sample_messages(),
            compaction_prompt="Custom prompt",
            goal="Ship context module",
        )
        fallback = HistorySummarizer(provider=None)
        fb_res = await fallback.summarize(
            _sample_messages(),
            compaction_prompt="Unused when provider absent",
            goal="Fix DB",
            file_paths=["packages/db/engine.py"],
            recent_errors=["ConnectionError"],
        )
        return fn_res, fb_res

    fn_res, fb_res = asyncio.run(_run())
    assert fn_res.used_llm is True
    assert calls[0][0] == "Custom prompt"
    assert fn_res.summary_chars < fn_res.source_chars

    assert fb_res.used_llm is False
    assert fb_res.summary_chars < fb_res.source_chars
    assert "Fix DB" in fb_res.summary
    assert "packages/db/engine.py" in fb_res.summary
    assert len(render_transcript(_sample_messages())) > len(
        extractive_summarize(_sample_messages(), max_chars=250)
    )
