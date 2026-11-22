"""Unit tests for video_playable checker."""

from __future__ import annotations

import struct
from pathlib import Path

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.video_playable.checker import (
    VideoPlayableChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem


def _write_minimal_avi(path: Path, width: int, height: int, frames: int) -> None:
    avih_payload = struct.pack(
        "<10I", 33333, 100000, 0, 0, frames, 0, 1, 0, width, height
    )
    avih = b"avih" + struct.pack("<I", len(avih_payload)) + avih_payload
    body = b"AVI " + avih
    riff = b"RIFF" + struct.pack("<I", len(body)) + body
    path.write_bytes(riff)


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_video",
        text="Video is playable",
        checker="video_playable",
        params=params,
    )


@pytest.mark.unit
async def test_video_playable_passes_avi_and_mp4(tmp_path: Path) -> None:
    checker = VideoPlayableChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "video_playable"

    avi = tmp_path / "clip.avi"
    _write_minimal_avi(avi, 1280, 720, 60)
    res1 = await checker.check(
        _criterion(
            {
                "path": "clip.avi",
                "min_width": 640,
                "min_height": 480,
                "min_duration_s": 1.0,
            }
        ),
        [],
        workspace_root=tmp_path,
    )
    assert res1.outcome == CheckOutcome.pass_

    mp4 = tmp_path / "demo.mp4"
    mp4.write_bytes(
        b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom\x00\x00\x00\x08moov"
    )
    res2 = await checker.check(
        _criterion({"path": "demo.mp4"}), [], workspace_root=tmp_path
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_video_playable_fails_corrupt_header_and_low_resolution(
    tmp_path: Path,
) -> None:
    checker = VideoPlayableChecker()

    bad = tmp_path / "corrupt.mp4"
    bad.write_bytes(b"not a video container")
    res_bad = await checker.check(
        _criterion({"path": "corrupt.mp4"}), [], workspace_root=tmp_path
    )
    assert res_bad.outcome == CheckOutcome.fail
    assert res_bad.location == "corrupt.mp4"

    low_res = tmp_path / "small.avi"
    _write_minimal_avi(low_res, 320, 240, 30)
    res_res = await checker.check(
        _criterion({"path": "small.avi", "min_width": 1280, "min_height": 720}),
        [],
        workspace_root=tmp_path,
    )
    assert res_res.outcome == CheckOutcome.fail
    assert res_res.location == "small.avi"
