"""Unit tests for packages/tools/tts_speak/tool.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.common import new_task_id
from packages.tools.base import ToolContext
from packages.tools.tts_speak import TtsSpeakArgs, TtsSpeakTool
from packages.tools.tts_speak.providers.base import SynthesizedAudio


class _FakeTts:
    async def synthesize(
        self, text: str, *, voice: str | None = None, lang: str = "th"
    ) -> SynthesizedAudio:
        return SynthesizedAudio(data=text.encode("utf-8") + b"|", mime="audio/mpeg")


@pytest.mark.asyncio
async def test_tts_speak_splits_long_text_and_writes_audio(tmp_path: Path) -> None:
    tool = TtsSpeakTool(provider=_FakeTts(), max_chunk_chars=15)
    ctx = ToolContext(task_id=new_task_id(), workspace_dir=tmp_path)
    res = await tool.run(
        TtsSpeakArgs(text="Hello world this is a long narration", path="audio/out.mp3"),
        ctx,
    )
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["chunk_count"] >= 3
    out_file = tmp_path / "audio/out.mp3"
    assert out_file.is_file()
    assert b"|" in out_file.read_bytes()
