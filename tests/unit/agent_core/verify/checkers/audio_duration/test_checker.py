"""Unit tests for audio_duration checker."""

from __future__ import annotations

import struct
import wave
from pathlib import Path

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.audio_duration.checker import (
    AudioDurationChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem


def _write_wav(path: Path, duration_s: float, *, silent: bool) -> None:
    rate = 8000
    nframes = int(rate * duration_s)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        if silent:
            wf.writeframes(b"\x00\x00" * nframes)
        else:
            samples = [1000 if i % 2 == 0 else -1000 for i in range(nframes)]
            wf.writeframes(struct.pack(f"<{nframes}h", *samples))


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_audio",
        text="Audio duration and non-silence valid",
        checker="audio_duration",
        params=params,
    )


@pytest.mark.unit
async def test_audio_duration_passes_wav_and_metadata(tmp_path: Path) -> None:
    checker = AudioDurationChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "audio_duration"

    wav = tmp_path / "voice_th.wav"
    _write_wav(wav, 1.5, silent=False)
    res1 = await checker.check(
        _criterion(
            {"path": "voice_th.wav", "min_duration_s": 1.0, "max_duration_s": 5.0}
        ),
        [],
        workspace_root=tmp_path,
    )
    assert res1.outcome == CheckOutcome.pass_

    res2 = await checker.check(
        _criterion({"duration_s": 12.0, "min_duration_s": 5.0}), []
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_audio_duration_fails_silent_wav_and_too_short(tmp_path: Path) -> None:
    checker = AudioDurationChecker()

    silent_wav = tmp_path / "silent.wav"
    _write_wav(silent_wav, 1.0, silent=True)
    res_silent = await checker.check(
        _criterion(
            {"path": "silent.wav", "min_duration_s": 0.5, "reject_silence": True}
        ),
        [],
        workspace_root=tmp_path,
    )
    assert res_silent.outcome == CheckOutcome.fail
    assert res_silent.location == "silent.wav"

    short_wav = tmp_path / "short.wav"
    _write_wav(short_wav, 0.2, silent=False)
    res_short = await checker.check(
        _criterion({"path": "short.wav", "min_duration_s": 1.0}),
        [],
        workspace_root=tmp_path,
    )
    assert res_short.outcome == CheckOutcome.fail
    assert res_short.location == "short.wav"
