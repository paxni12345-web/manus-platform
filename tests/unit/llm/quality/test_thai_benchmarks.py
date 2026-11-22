"""Unit tests for ThaiBenchmarkRunner."""

from __future__ import annotations

from packages.contracts.llm import (
    LLMRequest,
    LLMResponse,
    StopReason,
    TextBlock,
    Usage,
)
from packages.llm.quality.thai_benchmarks import ThaiBenchmarkRunner


async def test_thai_benchmark_runner_executes_and_records_scores() -> None:
    runner = ThaiBenchmarkRunner()

    async def fake_invoke(req: LLMRequest) -> LLMResponse:
        prompt = req.messages[0].content[0]
        assert isinstance(prompt, TextBlock)
        if "02:00" in prompt.text:
            ans = "ระบบสำรองข้อมูลทำงานเวลา 02:00 น."
        elif "เสร็จสมบูรณ์" in prompt.text:
            ans = "แจ้งเตือน: งานเสร็จสมบูรณ์แล้ว"
        elif "คีย์" in prompt.text:
            ans = "1. เก็บคีย์ให้ปลอดภัย 2. จำกัดสิทธิ์เข้าถึง"
        else:
            ans = "def add(a, b):\n    # บวกเลขสองจำนวน\n    return a + b"
        return LLMResponse(
            content=[TextBlock(text=ans)],
            stop_reason=StopReason.end_turn,
            usage=Usage(tokens_in=15, tokens_out=20),
            model=req.model,
        )

    report = await runner.run("claude-sonnet-4-6", fake_invoke)
    assert report.total_cases == 4
    assert report.passed_cases == 4
    assert report.average_score == 1.0
    assert runner.scoreboard.get_entry("claude-sonnet-4-6", "thai:reading") is not None
