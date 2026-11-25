"""Unit tests for WatermarkPolicy."""

from __future__ import annotations

import pytest

from packages.contracts.realtime import RenderJob
from packages.realtime.video.watermark_policy import WatermarkMetadata, WatermarkPolicy


def test_watermark_policy_attaches_ai_metadata() -> None:
    policy = WatermarkPolicy()
    job = RenderJob(task_id="task-1", ai_watermarked=False)
    with pytest.raises(PermissionError):
        policy.verify_export(job, None)

    watermarked_job, meta = policy.attach(job)
    assert watermarked_job.ai_watermarked is True
    assert isinstance(meta, WatermarkMetadata)
    assert meta.ai_generated is True
    assert "ai_generated=true" in meta.to_ffmpeg_metadata_args()
    policy.verify_export(watermarked_job, meta)
