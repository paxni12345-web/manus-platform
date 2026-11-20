"""Unit tests for packages/llm/providers/replay.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.errors import ErrorCode
from packages.contracts.llm import (
    LLMMessage,
    LLMRequest,
    LLMRole,
    StopReason,
    TextBlock,
    Usage,
)
from packages.llm.errors import LLMError
from packages.llm.providers.replay import (
    CassetteMismatchError,
    ReplayProvider,
    canonical_request_hash,
)
from packages.llm.streaming import collect_stream


def _req(text: str = "hello replay") -> LLMRequest:
    return LLMRequest(
        model="claude-sonnet-4-6",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text=text)])],
    )


@pytest.mark.unit
async def test_replay_provider_matches_hash_streams_and_resets(tmp_path: Path) -> None:
    """Matches canonical SHA-256 request hash, streams response, and resets state."""
    req = _req("step one")
    cassette = tmp_path / "cassette.yaml"
    cassette.write_text(
        f"""
model: claude-sonnet-4-6
interactions:
  - request_hash: "{canonical_request_hash(req)}"
    request:
      model: claude-sonnet-4-6
      messages:
        - role: user
          content:
            - type: text
              text: "step one"
    response:
      stop_reason: end_turn
      usage:
        tokens_in: 15
        tokens_out: 6
      content:
        - type: text
          text: "replayed ok"
""",
        encoding="utf-8",
    )

    provider = ReplayProvider.from_yaml(cassette, chunk_size=5)
    resp = await provider.chat(req)
    assert resp.content == [TextBlock(text="replayed ok")]
    assert resp.usage == Usage(tokens_in=15, tokens_out=6)
    assert resp.stop_reason == StopReason.end_turn

    # Already consumed -> calling again without reset raises CassetteMismatchError.
    with pytest.raises(CassetteMismatchError):
        await provider.chat(req)

    provider.reset()
    streamed = await collect_stream(provider.stream(req))
    assert streamed.content == [TextBlock(text="replayed ok")]
    assert await provider.count_tokens(req) > 0


@pytest.mark.unit
async def test_replay_provider_mismatch_diff_and_recorded_errors(
    tmp_path: Path,
) -> None:
    """Raises unified diff on mismatch and replays recorded cassette error entries."""
    expected_req = _req("expected prompt")
    wrong_req = _req("different prompt")

    cassette_dir = tmp_path / "cassettes"
    cassette_dir.mkdir()
    (cassette_dir / "01_err.yaml").write_text(
        """
model: claude-sonnet-4-6
interactions:
  - request:
      model: claude-sonnet-4-6
      messages:
        - role: user
          content:
            - type: text
              text: "expected prompt"
    error:
      code: LLM_RATE_LIMITED
      message: "recorded 429 limit"
""",
        encoding="utf-8",
    )

    provider = ReplayProvider.from_directory(cassette_dir)

    with pytest.raises(CassetteMismatchError) as mismatch:
        await provider.chat(wrong_req)
    assert "expected prompt" in str(mismatch.value)
    assert "different prompt" in str(mismatch.value)

    with pytest.raises(LLMError) as recorded_err:
        await provider.chat(expected_req)
    assert recorded_err.value.code == ErrorCode.LLM_RATE_LIMITED
    assert "recorded 429 limit" in str(recorded_err.value)
