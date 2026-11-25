"""Video understanding, captioning, dubbing, safe FFmpeg rendering, and watermarking."""

from __future__ import annotations

from packages.realtime.video.captioning import CaptionGenerator, SubtitleCue
from packages.realtime.video.dubbing import (
    DubbingRequest,
    DubbingResult,
    VideoDubbingService,
)
from packages.realtime.video.ffmpeg_graph import FfmpegGraphBuilder
from packages.realtime.video.frame_sampler import FrameSampler, VideoFrame
from packages.realtime.video.gen_providers import (
    CreditReservationStore,
    VideoGenProvider,
    VideoGenRequest,
    VideoGenResult,
)
from packages.realtime.video.render_queue import RenderQueue
from packages.realtime.video.scene_detect import SceneCut, SceneDetector
from packages.realtime.video.timeline_spec import (
    TimelineClip,
    TimelineOverlay,
    TimelineSpec,
)
from packages.realtime.video.understanding import (
    VideoMoment,
    VideoUnderstandingResult,
    VideoUnderstandingService,
)
from packages.realtime.video.watermark_policy import WatermarkMetadata, WatermarkPolicy

__all__ = [
    "CaptionGenerator",
    "CreditReservationStore",
    "DubbingRequest",
    "DubbingResult",
    "FfmpegGraphBuilder",
    "FrameSampler",
    "RenderQueue",
    "SceneCut",
    "SceneDetector",
    "SubtitleCue",
    "TimelineClip",
    "TimelineOverlay",
    "TimelineSpec",
    "VideoDubbingService",
    "VideoFrame",
    "VideoGenProvider",
    "VideoGenRequest",
    "VideoGenResult",
    "VideoMoment",
    "VideoUnderstandingResult",
    "VideoUnderstandingService",
    "WatermarkMetadata",
    "WatermarkPolicy",
]
