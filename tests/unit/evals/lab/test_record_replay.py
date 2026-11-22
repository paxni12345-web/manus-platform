"""Unit tests for evals/lab/record_replay.py deterministic replay."""

from __future__ import annotations

import pytest

from evals.lab.record_replay import (
    CassetteRecorder,
    CassetteReplayer,
    ReplayMismatchError,
)


def test_replay_returns_identical_responses_every_time() -> None:
    rec = CassetteRecorder(
        cassette_id="cas-1",
        task_id="T01",
        model="mock-model",
        prompt_version="v2",
    )
    rec.record(
        "llm",
        "chat",
        {"messages": [{"role": "user", "content": "hi"}]},
        {"content": "hello", "tokens": 5},
        cost_usd=0.001,
    )
    rec.record(
        "tool",
        "file_read",
        {"path": "data.csv"},
        {"text": "a,b\n1,2"},
    )
    cassette = rec.build()

    run1 = CassetteReplayer(cassette)
    run2 = CassetteReplayer(cassette)

    req = {"messages": [{"role": "user", "content": "hi"}]}
    out1_llm = run1.replay("llm", "chat", req)
    out2_llm = run2.replay("llm", "chat", req)
    assert out1_llm == out2_llm == {"content": "hello", "tokens": 5}

    out1_tool = run1.replay("tool", "file_read", {"path": "data.csv"})
    out2_tool = run2.replay("tool", "file_read", {"path": "data.csv"})
    assert out1_tool == out2_tool == {"text": "a,b\n1,2"}
    assert run1.remaining == 0


def test_replay_mismatch_raises() -> None:
    rec = CassetteRecorder(cassette_id="cas-2", task_id="T02", model="m")
    rec.record("tool", "shell", {"cmd": "ls"}, {"stdout": "ok"})
    replayer = CassetteReplayer(rec.build(), strict=True)

    with pytest.raises(ReplayMismatchError):
        replayer.replay("tool", "shell", {"cmd": "pwd"})
